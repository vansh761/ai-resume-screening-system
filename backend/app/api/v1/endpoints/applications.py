"""Application endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.cache import get_analytics_cache
from app.api.pagination import Page, page_params
from app.db.session import get_db
from app.models.application import Application
from app.models.user import User, UserRole
from app.schemas.application import ApplicationCreate, ApplicationRead
from app.services.analytics_cache import AnalyticsCache
from app.services.application_service import (
    DuplicateApplicationError,
    ResumeNotOwnedError,
    ResumeNotReadyError,
    create_application,
    list_applications_for_candidate,
    list_applications_for_job,
)
from app.services.job_service import get_job
from app.services.pagination import PageParams
from app.services.resume_service import get_resume_for_candidate

router = APIRouter(prefix="/applications", tags=["Applications"])


def _to_page(applications: list[Application], total: int, params: PageParams) -> Page[ApplicationRead]:
    return Page[ApplicationRead](
        items=[ApplicationRead.model_validate(a) for a in applications],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )


@router.post("/", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
def apply_to_job(
    application_in: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CANDIDATE)),
    cache: AnalyticsCache = Depends(get_analytics_cache),
) -> ApplicationRead:
    job = get_job(db, application_in.job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    resume = get_resume_for_candidate(db, application_in.resume_id, current_user.id)
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    try:
        application = create_application(db, current_user.id, job, resume)
    except DuplicateApplicationError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except ResumeNotOwnedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ResumeNotReadyError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

    cache.invalidate(job.recruiter_id)
    return application


@router.get("/mine", response_model=Page[ApplicationRead])
def list_my_applications(
    params: PageParams = Depends(page_params),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CANDIDATE)),
) -> Page[ApplicationRead]:
    applications, total = list_applications_for_candidate(db, current_user.id, params)
    return _to_page(applications, total, params)


@router.get("/for-job/{job_id}", response_model=Page[ApplicationRead])
def list_applications_for_job_endpoint(
    job_id: uuid.UUID,
    params: PageParams = Depends(page_params),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.RECRUITER)),
) -> Page[ApplicationRead]:
    job = get_job(db, job_id)
    if job is None or job.recruiter_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    applications, total = list_applications_for_job(db, job_id, params)
    return _to_page(applications, total, params)
