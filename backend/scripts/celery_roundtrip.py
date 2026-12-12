"""
Real end-to-end check of the background-processing path.

The unit tests replace the Celery dispatch with an inline runner, so they can
never notice a broken broker: a dependency mix that could not talk to Redis once
passed every one of them. This script sends real tasks through real Redis to a
real worker that writes to real Postgres.

Needs a running worker (celery -A app.workers.celery_app worker), Redis, and
Postgres with migrations applied. It first waits for a worker to answer a ping
(a cold worker can need minutes to boot), then creates a temporary candidate and
two resumes, and removes everything it created when it finishes.

Run from backend/:
    python scripts/celery_roundtrip.py [task_timeout_seconds] [worker_wait_seconds]
Exit code 0 only if a valid resume ends COMPLETED and a corrupt one ends FAILED.
"""

import io
import logging
import sys
import time
import uuid
from pathlib import Path

# Run as `python scripts/x.py`, sys.path holds scripts/, not the backend root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docx import Document

from app.db.session import SessionLocal, engine
from app.models.resume import FileType, ProcessingStatus, Resume
from app.models.user import User, UserRole
from app.services.resume_service import dispatch_resume_processing
from app.services.storage import get_storage_backend
from app.workers.celery_app import celery_app

# DEBUG mode echoes every SQL statement; this script polls once a second, so silence it.
engine.echo = False
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

TIMEOUT = float(sys.argv[1]) if len(sys.argv) > 1 else 300
WORKER_WAIT = float(sys.argv[2]) if len(sys.argv) > 2 else 900
GOOD_TEXT = "Backend engineer with 5 years of experience building APIs with Python and FastAPI."
CORRUPT_BYTES = b"PK\x03\x04 zip signature but not a real docx"


def docx_bytes(text: str) -> bytes:
    document = Document()
    document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def wait_for_worker() -> bool:
    """True once a worker answers a ping. A booting worker doesn't, so this also waits out cold starts."""
    deadline = time.time() + WORKER_WAIT
    announced = False
    while time.time() < deadline:
        try:
            if celery_app.control.ping(timeout=3.0):
                return True
        except Exception as exc:  # broker unreachable
            print(f"  broker error while looking for a worker: {exc}")
        if not announced:
            print("waiting for a worker to answer a ping (a cold worker can need minutes to boot) ...")
            announced = True
        time.sleep(2)
    return False


def create_resume(db, candidate_id: uuid.UUID, label: str, content: bytes, stored_keys: list) -> uuid.UUID:
    key = f"{candidate_id}/{uuid.uuid4().hex}_{label}.docx"
    get_storage_backend().save(content, key)
    stored_keys.append(key)
    resume = Resume(
        candidate_id=candidate_id,
        original_filename=f"{label}.docx",
        storage_path=key,
        file_type=FileType.DOCX,
        processing_status=ProcessingStatus.PENDING,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume.id


def wait_until_processed(resume_id: uuid.UUID) -> dict | None:
    """Polls with a fresh session each time, so we see what the worker committed."""
    deadline = time.time() + TIMEOUT
    while time.time() < deadline:
        with SessionLocal() as db:
            resume = db.get(Resume, resume_id)
            if resume.processing_status != ProcessingStatus.PENDING:
                return {
                    "status": resume.processing_status,
                    "text": resume.parsed_text or "",
                    "years": resume.extracted_years_experience,
                    "embedding_size": len(resume.embedding) if resume.embedding else 0,
                }
        time.sleep(1)
    return None


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f" -- {detail}" if detail else ""))
    return ok


def main() -> int:
    print(f"looking for a worker (up to {WORKER_WAIT:.0f}s) ...")
    if not wait_for_worker():
        print(f"FAIL  no worker answered a ping within {WORKER_WAIT:.0f}s -- is it running, on the same Redis?")
        return 1
    print("worker answered a ping; starting")

    results: list[bool] = []
    stored_keys: list[str] = []
    user_id = None
    db = SessionLocal()
    try:
        user = User(
            email=f"roundtrip-{uuid.uuid4().hex[:10]}@example.invalid",
            hashed_password="x",
            full_name="Roundtrip Check",
            role=UserRole.CANDIDATE,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        user_id = user.id

        good_id = create_resume(db, user_id, "good", docx_bytes(GOOD_TEXT), stored_keys)
        bad_id = create_resume(db, user_id, "corrupt", CORRUPT_BYTES, stored_keys)

        started = time.time()
        dispatch_resume_processing(good_id)
        dispatch_resume_processing(bad_id)
        print("published 2 tasks through the real broker; waiting for the worker ...")

        good = wait_until_processed(good_id)
        if good is None:
            results.append(check(
                "valid resume leaves PENDING", False,
                f"still PENDING after {TIMEOUT:.0f}s; a worker answered a ping but did not finish "
                "(see: docker compose logs worker)",
            ))
        else:
            completed = good["status"] == ProcessingStatus.COMPLETED
            results.append(check(
                "valid resume reaches COMPLETED", completed,
                f"status={good['status'].value} after {time.time() - started:.1f}s",
            ))
            if completed:
                results.append(check("text was extracted", "Python" in good["text"]))
                results.append(check("years of experience extracted", good["years"] == 5.0, f"years={good['years']}"))
                results.append(check("embedding stored", good["embedding_size"] == 384, f"size={good['embedding_size']}"))

        bad = wait_until_processed(bad_id)
        if bad is None:
            results.append(check("corrupt resume leaves PENDING", False, f"still PENDING after {TIMEOUT:.0f}s"))
        else:
            results.append(check(
                "corrupt resume reaches FAILED", bad["status"] == ProcessingStatus.FAILED,
                f"status={bad['status'].value}",
            ))
    finally:
        try:
            db.rollback()
            if user_id is not None:
                leftover = db.get(User, user_id)
                if leftover is not None:
                    db.delete(leftover)  # cascades to the resumes
                    db.commit()
            for key in stored_keys:
                get_storage_backend().delete(key)
        except Exception as exc:  # cleanup must never hide the real result
            print(f"WARNING: cleanup failed ({exc}); remove user {user_id} and its uploaded files by hand")
        finally:
            db.close()

    ok = bool(results) and all(results)
    print("ROUND TRIP OK" if ok else "ROUND TRIP FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
