"""
Recruiter analytics endpoints (Milestone 13).

Not to be confused with /analysis (clustering, duplicates, similar resumes): those
are per-candidate tools, these are aggregate statistics for a dashboard.

Both endpoints are recruiter-only and scoped to the caller's own jobs. Results are
cached in Redis per recruiter (see app/services/analytics_cache.py); the endpoints
that change the numbers invalidate that cache.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.cache import get_analytics_cache
from app.api.deps import require_role
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.analytics import JobAnalytics, RecruiterOverview
from app.services.analytics_cache import AnalyticsCache
from app.services.analytics_service import job_analytics, recruiter_overview
from app.services.job_service import get_job

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=RecruiterOverview)
def get_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.RECRUITER)),
    cache: AnalyticsCache = Depends(get_analytics_cache),
) -> RecruiterOverview:
    data = cache.get_or_compute(current_user.id, "overview", lambda: recruiter_overview(db, current_user.id))
    return RecruiterOverview(**data)


@router.get("/jobs/{job_id}", response_model=JobAnalytics)
def get_job_analytics(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.RECRUITER)),
    cache: AnalyticsCache = Depends(get_analytics_cache),
) -> JobAnalytics:
    job = get_job(db, job_id)
    if job is None or job.recruiter_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    data = cache.get_or_compute(current_user.id, f"job:{job_id}", lambda: job_analytics(db, job))
    return JobAnalytics(**data)
