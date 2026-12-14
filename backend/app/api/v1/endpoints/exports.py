"""
Downloadable exports (Milestone 13): the ranked-applicants Excel file and the PDF scorecard.

Recruiter-only, and scoped to the caller's own jobs (anyone else's job or application is
a 404, so existence isn't revealed). Both endpoints share one per-user rate limit
because building a file is much heavier than a normal request.

Download names are built from IDs only, never from user text. Responses are marked
no-store because the files contain personal data (names, emails).
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.rate_limit import rate_limit_by_user
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User, UserRole
from app.services.application_service import get_application
from app.services.export_service import (
    build_applicants_workbook,
    fetch_ranked_applicants,
    fetch_scorecard_data,
)
from app.services.job_service import get_job
from app.services.scorecard_pdf import build_scorecard_pdf

router = APIRouter(
    prefix="/exports",
    tags=["Exports"],
    dependencies=[Depends(rate_limit_by_user("export", limit=10, window_seconds=60))],
)

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PDF_MEDIA_TYPE = "application/pdf"


def _download(content: bytes, media_type: str, filename: str, extra_headers: dict | None = None) -> Response:
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if extra_headers:
        headers.update(extra_headers)
    return Response(content=content, media_type=media_type, headers=headers)


@router.get("/jobs/{job_id}/applicants.xlsx")
def export_ranked_applicants(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.RECRUITER)),
) -> Response:
    job = get_job(db, job_id)
    if job is None or job.recruiter_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    rows, total = fetch_ranked_applicants(db, job.id, settings.EXPORT_MAX_ROWS)
    content = build_applicants_workbook(rows, total)
    extra = {"X-Export-Truncated": "true"} if total > len(rows) else None
    return _download(content, XLSX_MEDIA_TYPE, f"applicants-{job.id}.xlsx", extra)


@router.get("/applications/{application_id}/scorecard.pdf")
def export_scorecard(
    application_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.RECRUITER)),
) -> Response:
    application = get_application(db, application_id)
    if application is None or application.job.recruiter_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    if application.score is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="This application has not been scored yet"
        )

    content = build_scorecard_pdf(fetch_scorecard_data(application))
    return _download(content, PDF_MEDIA_TYPE, f"scorecard-{application.id}.pdf")
