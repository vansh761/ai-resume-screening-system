"""Resume endpoints: upload, fetch, and list -- scoped to the authenticated candidate."""

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.pagination import Page, page_params
from app.api.rate_limit import rate_limit_by_user
from app.core.config import settings
from app.db.session import get_db
from app.models.resume import Resume
from app.models.user import User, UserRole
from app.schemas.resume import ResumeRead, ResumeSummary
from app.services.pagination import PageParams
from app.services.resume_service import (
    FileTooLargeError,
    UnsupportedFileTypeError,
    get_resume_for_candidate,
    list_resumes_for_candidate,
    upload_resume,
)

router = APIRouter(prefix="/resumes", tags=["Resumes"])


def _to_resume_read(resume: Resume) -> ResumeRead:
    return ResumeRead(
        id=resume.id,
        original_filename=resume.original_filename,
        file_type=resume.file_type,
        processing_status=resume.processing_status,
        parsed_text=resume.parsed_text,
        created_at=resume.created_at,
        extracted_skills=sorted(rs.skill.name for rs in resume.resume_skills),
        years_experience=resume.extracted_years_experience,
        education_level=resume.extracted_education_level,
    )


@router.post(
    "/upload",
    response_model=ResumeRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_by_user("upload", limit=10, window_seconds=60))],
)
async def upload_resume_endpoint(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CANDIDATE)),
) -> ResumeRead:
    """
    Stores the resume and queues it for background processing.

    201 (not 202) because the Resume resource genuinely exists after
    this call; the body's `processing_status` ("pending" until a worker
    finishes) tells the client the asynchronous part is still running.
    Poll GET /resumes/{id} until it becomes "completed" or "failed".
    """
    # Read at most limit + 1 bytes: enough to detect "too large" without ever
    # holding an oversized upload in memory. (Starlette has already spooled the
    # multipart body to a temp file by this point; capping the request body
    # itself belongs at the reverse proxy.)
    file_bytes = await file.read(settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024 + 1)

    try:
        resume = upload_resume(db, current_user, file.filename, file_bytes)
    except UnsupportedFileTypeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except FileTooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc))

    return _to_resume_read(resume)


@router.get("/", response_model=Page[ResumeSummary])
def list_my_resumes(
    params: PageParams = Depends(page_params),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CANDIDATE)),
) -> Page[ResumeSummary]:
    resumes, total = list_resumes_for_candidate(db, current_user.id, params)
    return Page[ResumeSummary](
        items=[
            ResumeSummary(
                id=r.id,
                original_filename=r.original_filename,
                file_type=r.file_type,
                processing_status=r.processing_status,
                created_at=r.created_at,
                has_parsed_text=r.parsed_text is not None,
            )
            for r in resumes
        ],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )


@router.get("/{resume_id}", response_model=ResumeRead)
def get_my_resume(
    resume_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CANDIDATE)),
) -> ResumeRead:
    resume = get_resume_for_candidate(db, resume_id, current_user.id)
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return _to_resume_read(resume)
