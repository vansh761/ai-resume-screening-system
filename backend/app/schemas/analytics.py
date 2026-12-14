"""Pydantic schemas for recruiter analytics."""

import uuid
from typing import Optional

from pydantic import BaseModel


class SkillCount(BaseModel):
    skill: str
    count: int


class HistogramBucket(BaseModel):
    range: str
    count: int


class DailyCount(BaseModel):
    date: str
    count: int


class ScoreSummary(BaseModel):
    count: int
    average: Optional[float] = None
    median: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None


class RecruiterOverview(BaseModel):
    total_jobs: int
    jobs_by_status: dict[str, int]
    total_applications: int
    applications_by_status: dict[str, int]
    average_overall_score: Optional[float] = None


class JobAnalytics(BaseModel):
    job_id: uuid.UUID
    title: str
    status: str
    application_count: int
    applications_by_status: dict[str, int]
    score_summary: ScoreSummary
    score_histogram: list[HistogramBucket]
    top_applicant_skills: list[SkillCount]
    top_missing_required_skills: list[SkillCount]
    applications_per_day: list[DailyCount]
