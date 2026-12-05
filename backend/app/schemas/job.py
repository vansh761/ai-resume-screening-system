"""Pydantic schemas for job postings."""

import uuid
from datetime import datetime
from typing import Annotated, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.job import JobStatus
from app.models.resume import EducationLevel

# One skill name must fit Skill.name (String(100)); a job lists at most 50 skills.
SkillName = Annotated[str, Field(min_length=1, max_length=100)]
MAX_SKILLS_PER_JOB = 50


class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=10, max_length=20_000)
    min_experience_years: int = Field(default=0, ge=0, le=50)
    min_education_level: Optional[EducationLevel] = None
    department: Optional[str] = Field(default=None, max_length=100)  # Job.department is String(100)
    location: Optional[str] = Field(default=None, max_length=255)  # Job.location is String(255)
    required_skills: list[SkillName] = Field(default_factory=list, max_length=MAX_SKILLS_PER_JOB)
    preferred_skills: list[SkillName] = Field(default_factory=list, max_length=MAX_SKILLS_PER_JOB)


class JobStatusUpdate(BaseModel):
    status: JobStatus


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str
    department: Optional[str]
    location: Optional[str]
    min_experience_years: int
    min_education_level: Optional[EducationLevel]
    status: JobStatus
    created_at: datetime
    required_skills: list[str] = []
    preferred_skills: list[str] = []
