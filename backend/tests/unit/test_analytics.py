"""
Milestone 13: recruiter analytics.

Rows are inserted directly (no uploads, no embeddings) so the tests run in
seconds and every number can be checked by hand.
"""

import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

import app.services.job_service as job_service_module
from app.api.cache import get_analytics_cache
from app.models.application import Application, ApplicationStatus
from app.models.job import Job, JobStatus
from app.models.resume import FileType, ProcessingStatus, Resume
from app.models.score import Score
from app.models.skill import ResumeSkill, Skill
from app.models.user import User, UserRole
from tests.unit.analytics_fakes import InMemoryAnalyticsCache

OVERVIEW = "/api/v1/analytics/overview"


def _signup(client: TestClient, db_session, email: str, role: str):
    response = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": "supersecret123", "full_name": "Test User", "role": role},
    )
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    user = db_session.execute(select(User).where(User.email == email)).scalar_one()
    return headers, user


def _candidate(db_session, email: str) -> User:
    user = User(email=email, hashed_password="x", full_name="Candidate", role=UserRole.CANDIDATE)
    db_session.add(user)
    db_session.commit()
    return user


def _job(db_session, recruiter: User, status: JobStatus = JobStatus.OPEN) -> Job:
    job = Job(recruiter_id=recruiter.id, title="Role", description="A job description.", status=status)
    db_session.add(job)
    db_session.commit()
    return job


def _resume(db_session, candidate: User) -> Resume:
    resume = Resume(
        candidate_id=candidate.id,
        original_filename="r.docx",
        storage_path=f"/x/{uuid.uuid4().hex}",
        file_type=FileType.DOCX,
        processing_status=ProcessingStatus.COMPLETED,
    )
    db_session.add(resume)
    db_session.commit()
    return resume


def _application(
    db_session,
    job: Job,
    candidate: User,
    overall: float | None = None,
    status: ApplicationStatus = ApplicationStatus.APPLIED,
    created_at: datetime | None = None,
    explanation: dict | None = None,
    resume: Resume | None = None,
) -> Application:
    resume = resume or _resume(db_session, candidate)
    extra = {"created_at": created_at} if created_at else {}
    application = Application(job_id=job.id, resume_id=resume.id, status=status, **extra)
    db_session.add(application)
    db_session.commit()
    if overall is not None:
        db_session.add(Score(application_id=application.id, overall_score=overall, explanation=explanation or {}))
        db_session.commit()
    return application


# ------------------------------ overview ------------------------------


@pytest.mark.unit
def test_overview_for_a_recruiter_with_no_data(client: TestClient, db_session) -> None:
    headers, _ = _signup(client, db_session, "an-empty@example.com", "recruiter")

    body = client.get(OVERVIEW, headers=headers).json()

    assert body["total_jobs"] == 0
    assert body["total_applications"] == 0
    assert body["average_overall_score"] is None
    assert body["jobs_by_status"] == {"draft": 0, "open": 0, "closed": 0, "archived": 0}
    assert body["applications_by_status"] == {
        "applied": 0, "under_review": 0, "shortlisted": 0, "rejected": 0, "hired": 0,
    }


@pytest.mark.unit
def test_overview_counts_and_average_score(client: TestClient, db_session) -> None:
    headers, recruiter = _signup(client, db_session, "an-counts@example.com", "recruiter")
    candidate = _candidate(db_session, "an-counts-c@example.com")
    busy = _job(db_session, recruiter)
    _job(db_session, recruiter)
    _job(db_session, recruiter, status=JobStatus.DRAFT)
    _application(db_session, busy, candidate, overall=40.0)
    _application(db_session, busy, candidate, overall=80.0, status=ApplicationStatus.SHORTLISTED)

    body = client.get(OVERVIEW, headers=headers).json()

    assert body["total_jobs"] == 3
    assert body["jobs_by_status"]["open"] == 2
    assert body["jobs_by_status"]["draft"] == 1
    assert body["total_applications"] == 2
    assert body["applications_by_status"]["applied"] == 1
    assert body["applications_by_status"]["shortlisted"] == 1
    assert body["average_overall_score"] == 60.0


@pytest.mark.unit
def test_overview_only_counts_the_callers_own_data(client: TestClient, db_session) -> None:
    headers, _ = _signup(client, db_session, "an-scope-a@example.com", "recruiter")
    _, other = _signup(client, db_session, "an-scope-b@example.com", "recruiter")
    candidate = _candidate(db_session, "an-scope-c@example.com")
    _application(db_session, _job(db_session, other), candidate, overall=100.0)

    body = client.get(OVERVIEW, headers=headers).json()

    assert body["total_jobs"] == 0
    assert body["total_applications"] == 0
    assert body["average_overall_score"] is None


# ------------------------------ per-job ------------------------------


@pytest.mark.unit
def test_job_analytics_score_histogram_and_summary(client: TestClient, db_session) -> None:
    headers, recruiter = _signup(client, db_session, "an-hist@example.com", "recruiter")
    candidate = _candidate(db_session, "an-hist-c@example.com")
    job = _job(db_session, recruiter)
    for score in (5.0, 55.0, 55.0, 100.0):
        _application(db_session, job, candidate, overall=score)

    body = client.get(f"/api/v1/analytics/jobs/{job.id}", headers=headers).json()

    histogram = {bucket["range"]: bucket["count"] for bucket in body["score_histogram"]}
    assert len(histogram) == 10
    assert histogram["0-10"] == 1
    assert histogram["50-60"] == 2
    assert histogram["90-100"] == 1  # a perfect 100 belongs in the top bucket
    assert sum(histogram.values()) == 4
    assert body["score_summary"] == {"count": 4, "average": 53.75, "median": 55.0, "min": 5.0, "max": 100.0}
    assert body["application_count"] == 4


@pytest.mark.unit
def test_job_analytics_counts_applications_without_a_score(client: TestClient, db_session) -> None:
    headers, recruiter = _signup(client, db_session, "an-noscore@example.com", "recruiter")
    candidate = _candidate(db_session, "an-noscore-c@example.com")
    job = _job(db_session, recruiter)
    _application(db_session, job, candidate, overall=None)
    _application(db_session, job, candidate, overall=70.0, status=ApplicationStatus.HIRED)

    body = client.get(f"/api/v1/analytics/jobs/{job.id}", headers=headers).json()

    assert body["application_count"] == 2
    assert body["score_summary"]["count"] == 1
    assert body["applications_by_status"]["applied"] == 1
    assert body["applications_by_status"]["hired"] == 1


@pytest.mark.unit
def test_job_analytics_lists_most_common_missing_required_skills(client: TestClient, db_session) -> None:
    headers, recruiter = _signup(client, db_session, "an-missing@example.com", "recruiter")
    candidate = _candidate(db_session, "an-missing-c@example.com")
    job = _job(db_session, recruiter)
    explanations = [
        {"skills_match": {"missing_required_skills": ["Kubernetes", "Docker"]}},
        {"skills_match": {"missing_required_skills": ["Kubernetes"]}},
        {},  # an older score with no skills block must not break anything
    ]
    for explanation in explanations:
        _application(db_session, job, candidate, overall=50.0, explanation=explanation)

    body = client.get(f"/api/v1/analytics/jobs/{job.id}", headers=headers).json()

    assert body["top_missing_required_skills"] == [
        {"skill": "Kubernetes", "count": 2},
        {"skill": "Docker", "count": 1},
    ]


@pytest.mark.unit
def test_job_analytics_lists_top_applicant_skills(client: TestClient, db_session) -> None:
    headers, recruiter = _signup(client, db_session, "an-skills@example.com", "recruiter")
    candidate = _candidate(db_session, "an-skills-c@example.com")
    job = _job(db_session, recruiter)
    skills = {name: Skill(name=name, category="test") for name in ("Python", "FastAPI", "SQL")}
    db_session.add_all(skills.values())
    db_session.commit()
    for names in (["Python", "FastAPI"], ["Python"], ["Python", "SQL"]):
        resume = _resume(db_session, candidate)
        for name in names:
            db_session.add(ResumeSkill(resume_id=resume.id, skill_id=skills[name].id))
        db_session.commit()
        _application(db_session, job, candidate, overall=50.0, resume=resume)

    body = client.get(f"/api/v1/analytics/jobs/{job.id}", headers=headers).json()

    # Ties are broken alphabetically, so the order is stable.
    assert body["top_applicant_skills"] == [
        {"skill": "Python", "count": 3},
        {"skill": "FastAPI", "count": 1},
        {"skill": "SQL", "count": 1},
    ]


@pytest.mark.unit
def test_job_analytics_counts_applications_per_day(client: TestClient, db_session) -> None:
    headers, recruiter = _signup(client, db_session, "an-days@example.com", "recruiter")
    candidate = _candidate(db_session, "an-days-c@example.com")
    job = _job(db_session, recruiter)
    for day, hour in ((1, 9), (1, 17), (2, 10)):
        _application(db_session, job, candidate, created_at=datetime(2026, 3, day, hour, tzinfo=timezone.utc))

    body = client.get(f"/api/v1/analytics/jobs/{job.id}", headers=headers).json()

    assert body["applications_per_day"] == [
        {"date": "2026-03-01", "count": 2},
        {"date": "2026-03-02", "count": 1},
    ]


@pytest.mark.unit
def test_job_analytics_for_a_job_with_no_applications(client: TestClient, db_session) -> None:
    headers, recruiter = _signup(client, db_session, "an-none@example.com", "recruiter")
    job = _job(db_session, recruiter)

    body = client.get(f"/api/v1/analytics/jobs/{job.id}", headers=headers).json()

    assert body["application_count"] == 0
    assert body["score_summary"] == {"count": 0, "average": None, "median": None, "min": None, "max": None}
    assert [bucket["count"] for bucket in body["score_histogram"]] == [0] * 10
    assert body["top_applicant_skills"] == []
    assert body["top_missing_required_skills"] == []
    assert body["applications_per_day"] == []


@pytest.mark.unit
def test_job_analytics_for_someone_elses_job_is_404(client: TestClient, db_session) -> None:
    headers, _ = _signup(client, db_session, "an-404-a@example.com", "recruiter")
    _, other = _signup(client, db_session, "an-404-b@example.com", "recruiter")
    foreign_job = _job(db_session, other)

    assert client.get(f"/api/v1/analytics/jobs/{foreign_job.id}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/analytics/jobs/{uuid.uuid4()}", headers=headers).status_code == 404


@pytest.mark.unit
def test_analytics_endpoints_are_recruiter_only(client: TestClient, db_session) -> None:
    headers, _ = _signup(client, db_session, "an-cand@example.com", "candidate")

    assert client.get(OVERVIEW, headers=headers).status_code == 403
    assert client.get(f"/api/v1/analytics/jobs/{uuid.uuid4()}", headers=headers).status_code == 403


# ------------------------------ caching ------------------------------


@pytest.mark.unit
def test_overview_is_cached_until_something_changes(client: TestClient, db_session, monkeypatch) -> None:
    monkeypatch.setattr(job_service_module, "embed_text", lambda text: [0.0] * 384)  # skip the model
    cache = InMemoryAnalyticsCache()
    client.app.dependency_overrides[get_analytics_cache] = lambda: cache
    headers, _ = _signup(client, db_session, "an-cache@example.com", "recruiter")

    assert client.get(OVERVIEW, headers=headers).json()["total_jobs"] == 0
    assert client.get(OVERVIEW, headers=headers).json()["total_jobs"] == 0
    assert cache.computes == 1  # the second request was served from the cache

    created = client.post(
        "/api/v1/jobs/", headers=headers,
        json={"title": "Backend Engineer", "description": "Build and run backend services."},
    )
    assert created.status_code == 201
    assert len(cache.invalidations) == 1

    assert client.get(OVERVIEW, headers=headers).json()["total_jobs"] == 1
    assert cache.computes == 2  # recomputed, and the new number is correct


@pytest.mark.unit
def test_applying_and_changing_a_job_status_invalidate_the_recruiters_cache(
    client: TestClient, db_session
) -> None:
    cache = InMemoryAnalyticsCache()
    client.app.dependency_overrides[get_analytics_cache] = lambda: cache
    recruiter_headers, recruiter = _signup(client, db_session, "an-inv-r@example.com", "recruiter")
    candidate_headers, candidate = _signup(client, db_session, "an-inv-c@example.com", "candidate")
    job = _job(db_session, recruiter)
    resume = _resume(db_session, candidate)

    assert client.get(OVERVIEW, headers=recruiter_headers).json()["total_applications"] == 0

    applied = client.post(
        "/api/v1/applications/", headers=candidate_headers,
        json={"job_id": str(job.id), "resume_id": str(resume.id)},
    )
    assert applied.status_code == 201
    assert cache.invalidations == [recruiter.id]  # the JOB OWNER's cache, not the candidate's
    assert client.get(OVERVIEW, headers=recruiter_headers).json()["total_applications"] == 1

    closed = client.patch(
        f"/api/v1/jobs/{job.id}/status", headers=recruiter_headers, json={"status": "closed"}
    )
    assert closed.status_code == 200
    assert cache.invalidations == [recruiter.id, recruiter.id]
    assert client.get(OVERVIEW, headers=recruiter_headers).json()["jobs_by_status"]["closed"] == 1
