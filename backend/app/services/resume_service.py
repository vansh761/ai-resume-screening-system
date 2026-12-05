"""
Resume upload service.

Since Milestone 10, uploading is fast and asynchronous: validate, store
the file, create the Resume row as PENDING, commit, then enqueue
background processing (app/services/resume_processing_service.py,
executed by a Celery worker).

Commit BEFORE enqueue: the worker must be able to see the row.
Known gap: if this process dies between the commit and the enqueue,
the resume stays PENDING forever. Production fixes are a periodic
sweeper (Celery Beat) that re-enqueues stale PENDING resumes, or a
transactional outbox. scripts/requeue_stale_pending.py is the manual
version of that sweeper.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging_config import get_logger
from app.models.resume import FileType, ProcessingStatus, Resume
from app.models.user import User
from app.services.pagination import PageParams, paginate_query
from app.services.storage import get_storage_backend
from app.utils.filenames import sanitize_filename

logger = get_logger(__name__)

ALLOWED_EXTENSION_TO_FILETYPE = {
    ".pdf": FileType.PDF,
    ".docx": FileType.DOCX,
}


class UnsupportedFileTypeError(Exception):
    pass


class FileTooLargeError(Exception):
    pass


def _matches_signature(file_bytes: bytes, file_type: FileType) -> bool:
    """
    Cheap content check, so a renamed text file is rejected at the door
    instead of becoming a stored file plus a task that is bound to fail.
    DOCX is a zip archive, which starts with the four bytes 50 4B 03 04.
    PDF readers accept the "%PDF-" marker anywhere in the first 1024 bytes,
    so we do too. This only checks the file's claimed type; it does not
    prove the file is valid or safe, and the parsers still handle bad input.
    """
    if file_type == FileType.PDF:
        return b"%PDF-" in file_bytes[:1024]
    if file_type == FileType.DOCX:
        return file_bytes.startswith(b"PK\x03\x04")
    return False


def _validate_and_resolve_file_type(filename: str, file_bytes: bytes) -> FileType:
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in ALLOWED_EXTENSION_TO_FILETYPE:
        raise UnsupportedFileTypeError(
            f"Unsupported file extension '{suffix}'. "
            f"Allowed: {', '.join(settings.ALLOWED_RESUME_EXTENSIONS)}"
        )

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise FileTooLargeError(
            f"File exceeds the maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB"
        )

    file_type = ALLOWED_EXTENSION_TO_FILETYPE[suffix]
    if not _matches_signature(file_bytes, file_type):
        raise UnsupportedFileTypeError(
            f"File content does not look like a {file_type.value.upper()} file."
        )
    return file_type


def dispatch_resume_processing(resume_id: uuid.UUID) -> None:
    """
    Enqueues background processing for a resume.

    This is a deliberate seam: it is a module-level function so tests
    can replace it with an inline runner (see tests/unit/conftest.py).
    The Celery import is lazy so merely importing this module never
    touches the broker.
    """
    from app.workers.tasks import process_resume_task

    process_resume_task.delay(str(resume_id))


def upload_resume(db: Session, candidate: User, filename: str, file_bytes: bytes) -> Resume:
    """
    Validates and stores an upload, then enqueues processing.

    Returns the Resume immediately, typically still PENDING. If the
    broker is unreachable the resume is marked FAILED (visible to the
    user) rather than left PENDING forever.
    """
    filename = sanitize_filename(filename)
    file_type = _validate_and_resolve_file_type(filename, file_bytes)

    storage_key = f"{candidate.id}/{uuid.uuid4().hex}_{filename}"
    storage = get_storage_backend()
    storage.save(file_bytes, storage_key)

    resume = Resume(
        candidate_id=candidate.id,
        original_filename=filename,
        storage_path=storage_key,
        file_type=file_type,
        parsed_text=None,
        processing_status=ProcessingStatus.PENDING,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)

    try:
        dispatch_resume_processing(resume.id)
    except Exception:
        logger.exception(f"Failed to enqueue processing for resume {resume.id}")
        db.rollback()
        resume.processing_status = ProcessingStatus.FAILED
        db.commit()

    return resume


def get_resume_for_candidate(db: Session, resume_id: uuid.UUID, candidate_id: uuid.UUID) -> Resume | None:
    return db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.candidate_id == candidate_id)
    ).scalar_one_or_none()


def list_resumes_for_candidate(
    db: Session, candidate_id: uuid.UUID, params: PageParams
) -> tuple[list[Resume], int]:
    """One candidate's resumes, newest first (id breaks ties so pages are stable)."""
    stmt = (
        select(Resume)
        .where(Resume.candidate_id == candidate_id)
        .order_by(Resume.created_at.desc(), Resume.id)
    )
    return paginate_query(db, stmt, params)
