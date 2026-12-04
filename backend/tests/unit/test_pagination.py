"""
Milestone 11: pagination.

Rows are inserted directly (no uploads, no embeddings) with explicit,
increasing timestamps, so ordering is deterministic and the tests run
in seconds.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.models.application import Application
from app.models.job import Job, JobStatus
from app.models.resume import FileType, Resume
from app.models.score import Score
from app.models.user import User, UserRole
from app.services.pagination import PageParams, paginate_query

BASE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _signup(client: TestClient, db_session, email: str, role: str):
    response = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": "supersecret123", "full_name": "Test User", "role": role},
    )
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    user = db_session.execute(select(User).where(User.email == email)).scalar_one()
    return headers, user


def _make_user(db_session, email: str, role: UserRole) -> User:
    user = User(email=email, hashed_password="x", full_name="Test User", role=role)
    db_session.add(user)
    db_session.commit()
    return user


def _add_resumes(db_session, candidate: User, count: int) -> list[Resume]:
    resumes = []
    for i in range(count):
        resume = Resume(
            candidate_id=candidate.id,
            original_filename=f"r{i}.docx",
            storage_path=f"/x/{candidate.id}/{i}",
            file_type=FileType.DOCX,
            created_at=BASE_TIME + timedelta(seconds=i),
        )
        db_session.add(resume)
        resumes.append(resume)
    db_session.commit()
    return resumes


def _resume_stmt(candidate: User):
    return (
        select(Resume)
        .where(Resume.candidate_id == candidate.id)
        .order_by(Resume.created_at.desc(), Resume.id)
    )


# ------------------------------ helper ------------------------------


@pytest.mark.unit
def test_paginate_query_slices_and_reports_total(db_session) -> None:
    candidate = _make_user(db_session, "pg-helper@example.com", UserRole.CANDIDATE)
    _add_resumes(db_session, candidate, 7)

    items, total = paginate_query(db_session, _resume_stmt(candidate), PageParams(limit=3, offset=0))
    assert (len(items), total) == (3, 7)

    items, total = paginate_query(db_session, _resume_stmt(candidate), PageParams(limit=3, offset=6))
    assert (len(items), total) == (1, 7)

    items, total = paginate_query(db_session, _resume_stmt(candidate), PageParams(limit=3, offset=100))
    assert (items, total) == ([], 7)


@pytest.mark.unit
def test_pages_cover_every_item_exactly_once(db_session) -> None:
    candidate = _make_user(db_session, "pg-cover@example.com", UserRole.CANDIDATE)
    resumes = _add_resumes(db_session, candidate, 7)

    seen = []
    for offset in (0, 3, 6):
        items, _ = paginate_query(db_session, _resume_stmt(candidate), PageParams(limit=3, offset=offset))
        seen.extend(r.id for r in items)

    assert len(seen) == 7
    assert set(seen) == {r.id for r in resumes}


# ------------------------------ resumes ------------------------------


@pytest.mark.unit
def test_resume_list_is_newest_first_with_envelope(client: TestClient, db_session) -> None:
    headers, candidate = _signup(client, db_session, "pg-resumes@example.com", "candidate")
    _add_resumes(db_session, candidate, 5)

    first = client.get("/api/v1/resumes/?limit=2&offset=0", headers=headers).json()
    assert [i["original_filename"] for i in first["items"]] == ["r4.docx", "r3.docx"]
    assert (first["total"], first["limit"], first["offset"]) == (5, 2, 0)

    second = client.get("/api/v1/resumes/?limit=2&offset=2", headers=headers).json()
    assert [i["original_filename"] for i in second["items"]] == ["r2.docx", "r1.docx"]

    last = client.get("/api/v1/resumes/?limit=2&offset=4", headers=headers).json()
    assert [i["original_filename"] for i in last["items"]] == ["r0.docx"]


@pytest.mark.unit
def test_resume_list_only_counts_own_resumes(client: TestClient, db_session) -> None:
    _, candidate_a = _signup(client, db_session, "pg-own-a@example.com", "candidate")
    headers_b, candidate_b = _signup(client, db_session, "pg-own-b@example.com", "candidate")
    _add_resumes(db_session, candidate_a, 3)
    _add_resumes(db_session, candidate_b, 1)

    body = client.get("/api/v1/resumes/", headers=headers_b).json()
    assert body["total"] == 1
    assert len(body["items"]) == 1


@pytest.mark.unit
def test_invalid_page_params_are_rejected(client: TestClient, db_session) -> None:
    headers, _ = _signup(client, db_session, "pg-invalid@example.com", "candidate")
    for query in ("limit=0", f"limit={settings.MAX_PAGE_SIZE + 1}", "offset=-1", "limit=abc"):
        response = client.get(f"/api/v1/resumes/?{query}", headers=headers)
        assert response.status_code == 422, query


@pytest.mark.unit
def test_default_page_size_is_applied(client: TestClient, db_session) -> None:
    headers, candidate = _signup(client, db_session, "pg-default@example.com", "candidate")
    _add_resumes(db_session, candidate, settings.DEFAULT_PAGE_SIZE + 5)

    body = client.get("/api/v1/resumes/", headers=headers).json()
    assert len(body["items"]) == settings.DEFAULT_PAGE_SIZE
    assert body["total"] == settings.DEFAULT_PAGE_SIZE + 5
    assert body["limit"] == settings.DEFAULT_PAGE_SIZE


# ------------------------------ jobs ------------------------------


@pytest.mark.unit
def test_job_list_is_scoped_by_role_and_counted(client: TestClient, db_session) -> None:
    headers_a, recruiter_a = _signup(client, db_session, "pg-recruiter-a@example.com", "recruiter")
    _, recruiter_b = _signup(client, db_session, "pg-recruiter-b@example.com", "recruiter")
    candidate_headers, _ = _signup(client, db_session, "pg-job-candidate@example.com", "candidate")

    for recruiter, status in [
        (recruiter_a, JobStatus.OPEN), (recruiter_a, JobStatus.OPEN), (recruiter_a, JobStatus.DRAFT),
        (recruiter_b, JobStatus.OPEN),
    ]:
        db_session.add(Job(recruiter_id=recruiter.id, title="Role", description="A job description.", status=status))
    db_session.commit()

    own = client.get("/api/v1/jobs/", headers=headers_a).json()
    assert own["total"] == 3  # its own two open jobs plus its draft; never recruiter B's

    visible = client.get("/api/v1/jobs/?limit=2", headers=candidate_headers).json()
    assert visible["total"] == 3  # open jobs from every recruiter; no drafts
    assert len(visible["items"]) == 2


# ------------------------------ ranked applications ------------------------------


def _job_with_scored_applications(db_session, recruiter: User, candidate: User, scores: list[float]) -> Job:
    job = Job(recruiter_id=recruiter.id, title="Role", description="A job description.", status=JobStatus.OPEN)
    db_session.add(job)
    db_session.commit()
    resumes = _add_resumes(db_session, candidate, len(scores))
    for resume, overall in zip(resumes, scores):
        application = Application(job_id=job.id, resume_id=resume.id)
        db_session.add(application)
        db_session.commit()
        db_session.add(Score(application_id=application.id, overall_score=overall, explanation={}))
    db_session.commit()
    return job


@pytest.mark.unit
def test_ranked_applications_are_best_first_and_paginated(client: TestClient, db_session) -> None:
    headers, recruiter = _signup(client, db_session, "pg-rank-recruiter@example.com", "recruiter")
    _, candidate = _signup(client, db_session, "pg-rank-candidate@example.com", "candidate")
    job = _job_with_scored_applications(db_session, recruiter, candidate, [10.0, 90.0, 50.0])

    page_one = client.get(f"/api/v1/applications/for-job/{job.id}?limit=2", headers=headers).json()
    assert page_one["total"] == 3
    assert [i["score"]["overall_score"] for i in page_one["items"]] == [90.0, 50.0]

    page_two = client.get(f"/api/v1/applications/for-job/{job.id}?limit=2&offset=2", headers=headers).json()
    assert [i["score"]["overall_score"] for i in page_two["items"]] == [10.0]


@pytest.mark.unit
def test_tied_scores_never_repeat_or_vanish_across_pages(client: TestClient, db_session) -> None:
    """
    Five applications with the same score: without a unique tiebreaker in
    ORDER BY, the database may order equal rows differently per request,
    so an application could appear on two pages or on none.
    """
    headers, recruiter = _signup(client, db_session, "pg-tie-recruiter@example.com", "recruiter")
    _, candidate = _signup(client, db_session, "pg-tie-candidate@example.com", "candidate")
    job = _job_with_scored_applications(db_session, recruiter, candidate, [50.0] * 5)

    seen = []
    for offset in (0, 2, 4):
        body = client.get(f"/api/v1/applications/for-job/{job.id}?limit=2&offset={offset}", headers=headers).json()
        seen.extend(item["id"] for item in body["items"])

    assert body["total"] == 5
    assert len(seen) == 5
    assert len(set(seen)) == 5
