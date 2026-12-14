"""
Recruiter analytics (Milestone 13): the numbers behind the dashboard.

Plain counts use SQL GROUP BY. Anything that reads the `explanation` JSON column
or buckets dates is done in Python after fetching the rows: JSON and date SQL
differs between PostgreSQL (production) and SQLite (the unit tests), and the
rows per job are few enough that this costs nothing.

Everything returned is JSON-safe (strings, numbers, lists, dicts), because the
result is stored in the Redis cache as JSON.
"""

import statistics
import uuid
from collections import Counter
from datetime import timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.application import Application, ApplicationStatus
from app.models.job import Job, JobStatus
from app.models.score import Score
from app.models.skill import ResumeSkill, Skill

HISTOGRAM_BUCKETS = 10
TOP_N = 10


def _round(value) -> float | None:
    return None if value is None else round(float(value), 2)


def _top(counter: Counter) -> list[dict]:
    ranked = sorted(counter.items(), key=lambda item: (-item[1], item[0]))[:TOP_N]
    return [{"skill": name, "count": count} for name, count in ranked]


def recruiter_overview(db: Session, recruiter_id: uuid.UUID) -> dict:
    job_counts = dict(
        db.execute(
            select(Job.status, func.count()).where(Job.recruiter_id == recruiter_id).group_by(Job.status)
        ).all()
    )
    application_counts = dict(
        db.execute(
            select(Application.status, func.count())
            .select_from(Application)
            .join(Job, Job.id == Application.job_id)
            .where(Job.recruiter_id == recruiter_id)
            .group_by(Application.status)
        ).all()
    )
    average = db.scalar(
        select(func.avg(Score.overall_score))
        .select_from(Score)
        .join(Application, Application.id == Score.application_id)
        .join(Job, Job.id == Application.job_id)
        .where(Job.recruiter_id == recruiter_id)
    )
    return {
        "total_jobs": sum(job_counts.values()),
        "jobs_by_status": {s.value: job_counts.get(s, 0) for s in JobStatus},
        "total_applications": sum(application_counts.values()),
        "applications_by_status": {s.value: application_counts.get(s, 0) for s in ApplicationStatus},
        "average_overall_score": _round(average),
    }


def job_analytics(db: Session, job: Job) -> dict:
    # Outer join: an application whose score was never saved still counts as an application.
    rows = db.execute(
        select(Application.created_at, Application.status, Score.overall_score, Score.explanation)
        .select_from(Application)
        .outerjoin(Score, Score.application_id == Application.id)
        .where(Application.job_id == job.id)
    ).all()

    status_counts = Counter(row.status for row in rows)
    scores = [row.overall_score for row in rows if row.overall_score is not None]

    buckets = [0] * HISTOGRAM_BUCKETS
    for score in scores:
        buckets[max(0, min(int(score // 10), HISTOGRAM_BUCKETS - 1))] += 1

    missing: Counter = Counter()
    for row in rows:
        explanation = row.explanation
        if isinstance(explanation, dict):
            skills_block = explanation.get("skills_match")
            if isinstance(skills_block, dict):
                missing.update(skills_block.get("missing_required_skills") or [])

    skill_rows = db.execute(
        select(Skill.name, func.count())
        .select_from(ResumeSkill)
        .join(Skill, Skill.id == ResumeSkill.skill_id)
        .join(Application, Application.resume_id == ResumeSkill.resume_id)
        .where(Application.job_id == job.id)
        .group_by(Skill.name)
    ).all()

    per_day: Counter = Counter()
    for row in rows:
        created = row.created_at
        if created.tzinfo is not None:
            created = created.astimezone(timezone.utc)
        per_day[created.date().isoformat()] += 1

    return {
        "job_id": str(job.id),
        "title": job.title,
        "status": job.status.value,
        "application_count": len(rows),
        "applications_by_status": {s.value: status_counts.get(s, 0) for s in ApplicationStatus},
        "score_summary": {
            "count": len(scores),
            "average": _round(statistics.fmean(scores)) if scores else None,
            "median": _round(statistics.median(scores)) if scores else None,
            "min": _round(min(scores)) if scores else None,
            "max": _round(max(scores)) if scores else None,
        },
        "score_histogram": [
            {"range": f"{i * 10}-{(i + 1) * 10}", "count": count} for i, count in enumerate(buckets)
        ],
        "top_applicant_skills": _top(Counter(dict(skill_rows))),
        "top_missing_required_skills": _top(missing),
        "applications_per_day": [{"date": day, "count": count} for day, count in sorted(per_day.items())],
    }
