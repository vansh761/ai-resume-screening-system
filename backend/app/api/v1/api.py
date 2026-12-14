"""Versioned API router aggregation."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    analysis,
    analytics,
    applications,
    auth,
    exports,
    insights,
    jobs,
    resumes,
    search,
    users,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(resumes.router)
api_router.include_router(search.router)
api_router.include_router(jobs.router)
api_router.include_router(applications.router)
api_router.include_router(analysis.router)
api_router.include_router(insights.router)
api_router.include_router(analytics.router)
api_router.include_router(exports.router)
