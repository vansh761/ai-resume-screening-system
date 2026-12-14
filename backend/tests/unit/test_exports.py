"""
Milestone 13: the Excel export and the PDF scorecard.

Rows are inserted directly (no uploads, no embeddings), and the file builders are also
tested on plain dataclasses, so no database is needed for most of this.
"""

import io
import uuid

import pdfplumber
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select

from app.ai.scoring import SCORING_WEIGHTS
from app.api.rate_limit import get_rate_limiter
from app.core.config import settings
from app.models.application import Application, ApplicationStatus
from app.models.job import Job, JobStatus
from app.models.resume import EducationLevel, FileType, ProcessingStatus, Resume
from app.models.score import Score
from app.models.user import User
from app.services.export_service import (
    EXPORT_HEADERS,
    ApplicantRow,
    build_applicants_workbook,
    sanitize_cell,
)
from app.services.scorecard_pdf import ScorecardData, build_scorecard_pdf
from tests.unit.rate_limit_fakes import RecordingLimiter

FORMULA_NAME = '=HYPERLINK("http://evil.example","click")'

SCORES = {
    "skills_match_score": 80.0, "experience_match_score": 100.0, "education_match_score": 100.0,
    "semantic_similarity_score": 60.0, "ats_score": 50.0, "resume_quality_score": 40.0,
    "certification_score": 0.0, "project_score": 20.0,
}
EXPLANATION = {
    "weights_used": dict(SCORING_WEIGHTS),
    "skills_match": {
        "matched_required_skills": ["Python", "FastAPI"],
        "matched_preferred_skills": ["Docker"],
        "missing_required_skills": ["Kubernetes"],
    },
    "experience_match": {"resume_years_experience": 5.0, "job_min_years_required": 3},
    "education_match": {"resume_education_level": "bachelor", "job_min_education_level": "bachelor"},
    "semantic_similarity": {"cosine_similarity": 0.6},
    "ats_compatibility": {
        "section_headers_found": ["experience", "skills"], "has_email": True, "has_phone": False, "word_count": 320,
    },
    "resume_quality": {"bullet_point_count": 4, "word_count": 320},
    "certifications": {"mention_count": 0},
    "projects": {"mention_count": 1},
}


def _row(**overrides) -> ApplicantRow:
    values = dict(
        rank=1, candidate_name="Jane Doe", candidate_email="jane@example.com", status="applied",
        overall=81.5, skills=90.0, experience=100.0, education=100.0, semantic=70.0, ats=60.0,
        quality=50.0, certifications=0.0, projects=25.0, years_experience=5.0, education_level="bachelor",
        matched_required=["Python", "FastAPI"], matched_preferred=["Docker"], missing_required=["Kubernetes"],
        applied_on="2026-03-01", resume_filename="jane.docx",
    )
    values.update(overrides)
    return ApplicantRow(**values)


def _scorecard(**overrides) -> ScorecardData:
    values = dict(
        job_title="Backend Engineer", candidate_name="Jane Doe", candidate_email="jane@example.com",
        resume_filename="jane.docx", status="applied", applied_on="2026-03-01", overall=71.0,
        scores=dict(SCORES), explanation=dict(EXPLANATION),
    )
    values.update(overrides)
    return ScorecardData(**values)


def _sheet(data: bytes):
    return load_workbook(io.BytesIO(data)).active


def _records(sheet) -> list[dict]:
    headers = [cell.value for cell in sheet[1]]
    return [dict(zip(headers, values)) for values in sheet.iter_rows(min_row=2, values_only=True)]


def _pdf_text(data: bytes) -> str:
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _signup(client: TestClient, db_session, email: str, role: str, full_name: str = "Test User"):
    response = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": "supersecret123", "full_name": full_name, "role": role},
    )
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    user = db_session.execute(select(User).where(User.email == email)).scalar_one()
    return headers, user


def _job(db_session, recruiter: User) -> Job:
    job = Job(recruiter_id=recruiter.id, title="Backend Engineer", description="A job description.", status=JobStatus.OPEN)
    db_session.add(job)
    db_session.commit()
    return job


def _application(db_session, job: Job, candidate: User, overall: float, scored: bool = True) -> Application:
    resume = Resume(
        candidate_id=candidate.id, original_filename="jane.docx", storage_path=f"/x/{uuid.uuid4().hex}",
        file_type=FileType.DOCX, processing_status=ProcessingStatus.COMPLETED,
        extracted_years_experience=4.0, extracted_education_level=EducationLevel.BACHELOR,
    )
    db_session.add(resume)
    db_session.commit()
    application = Application(job_id=job.id, resume_id=resume.id, status=ApplicationStatus.APPLIED)
    db_session.add(application)
    db_session.commit()
    if scored:
        db_session.add(
            Score(
                application_id=application.id, overall_score=overall, skills_match_score=overall,
                explanation=dict(EXPLANATION),
            )
        )
        db_session.commit()
    return application


# --------------------------- sanitize_cell ---------------------------


@pytest.mark.unit
@pytest.mark.parametrize("value", ["=1+1", "+1", "-1", "@SUM(A1)", "\t=cmd", "\r=cmd"])
def test_sanitize_cell_neutralizes_formula_prefixes(value) -> None:
    assert sanitize_cell(value) == "'" + value


@pytest.mark.unit
@pytest.mark.parametrize("value", ["Jane Doe", "a=b", "5 years", 3, 4.5, None])
def test_sanitize_cell_leaves_normal_values_alone(value) -> None:
    assert sanitize_cell(value) == value


@pytest.mark.unit
def test_sanitize_cell_strips_control_characters_before_checking_the_prefix() -> None:
    assert sanitize_cell("a\x00b") == "ab"
    assert sanitize_cell("\x00=1") == "'=1"


# --------------------------- the workbook ---------------------------


@pytest.mark.unit
def test_workbook_has_the_expected_columns_and_values() -> None:
    sheet = _sheet(build_applicants_workbook([_row()], total=1))

    assert [cell.value for cell in sheet[1]] == EXPORT_HEADERS
    record = _records(sheet)[0]
    assert record["Rank"] == 1
    assert record["Candidate"] == "Jane Doe"
    assert record["Overall score"] == 81.5
    assert record["Matched required skills"] == "Python, FastAPI"
    assert record["Missing required skills"] == "Kubernetes"
    assert record["Applied on"] == "2026-03-01"


@pytest.mark.unit
def test_workbook_never_contains_a_formula_cell() -> None:
    rows = [
        _row(rank=1, candidate_name=FORMULA_NAME, candidate_email="=cmd@example.com"),
        _row(rank=2, candidate_name="+1"),
        _row(rank=3, candidate_name="-2+3"),
        _row(rank=4, candidate_name="@SUM(1)"),
        _row(rank=5, candidate_name="\t=1"),
    ]
    sheet = _sheet(build_applicants_workbook(rows, total=5))

    for row in sheet.iter_rows():
        for cell in row:
            assert cell.data_type != "f", f"formula in {cell.coordinate}: {cell.value!r}"
    assert _records(sheet)[0]["Candidate"] == "'" + FORMULA_NAME


@pytest.mark.unit
def test_workbook_with_no_rows_has_only_the_header() -> None:
    sheet = _sheet(build_applicants_workbook([], total=0))

    assert [cell.value for cell in sheet[1]] == EXPORT_HEADERS
    assert _records(sheet) == []


@pytest.mark.unit
def test_workbook_says_so_when_it_was_truncated() -> None:
    sheet = _sheet(build_applicants_workbook([_row()], total=5))

    cells = [value for row in sheet.iter_rows(values_only=True) for value in row if value]
    assert "Export limited to the best 1 of 5 applicants." in cells


# --------------------------- the Excel endpoint ---------------------------


@pytest.mark.unit
def test_excel_download_is_ranked_scoped_and_labelled(client: TestClient, db_session, monkeypatch) -> None:
    headers, recruiter = _signup(client, db_session, "ex-rec@example.com", "recruiter")
    _, candidate = _signup(client, db_session, "ex-cand@example.com", "candidate", full_name="Jane Doe")
    job = _job(db_session, recruiter)
    other_job = _job(db_session, recruiter)
    for overall in (40.0, 80.0, 60.0):
        _application(db_session, job, candidate, overall)
    _application(db_session, other_job, candidate, 99.0)  # another job: must not appear
    _application(db_session, job, candidate, 0.0, scored=False)  # never scored: must not appear

    response = client.get(f"/api/v1/exports/jobs/{job.id}/applicants.xlsx", headers=headers)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert response.headers["content-disposition"] == f'attachment; filename="applicants-{job.id}.xlsx"'
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "x-export-truncated" not in response.headers
    records = _records(_sheet(response.content))
    assert [record["Overall score"] for record in records] == [80.0, 60.0, 40.0]
    assert [record["Rank"] for record in records] == [1, 2, 3]
    assert records[0]["Candidate"] == "Jane Doe"
    assert records[0]["Email"] == "ex-cand@example.com"
    assert records[0]["Missing required skills"] == "Kubernetes"
    assert records[0]["Years of experience"] == 4.0
    assert records[0]["Education level"] == "bachelor"

    monkeypatch.setattr(settings, "EXPORT_MAX_ROWS", 1)
    truncated = client.get(f"/api/v1/exports/jobs/{job.id}/applicants.xlsx", headers=headers)

    assert truncated.headers["x-export-truncated"] == "true"
    sheet = _sheet(truncated.content)
    assert [record["Overall score"] for record in _records(sheet) if isinstance(record["Rank"], int)] == [80.0]
    cells = [value for row in sheet.iter_rows(values_only=True) for value in row if value]
    assert "Export limited to the best 1 of 3 applicants." in cells


@pytest.mark.unit
def test_excel_export_is_scoped_to_the_job_owner(client: TestClient, db_session) -> None:
    headers, _ = _signup(client, db_session, "ex-own-a@example.com", "recruiter")
    _, other = _signup(client, db_session, "ex-own-b@example.com", "recruiter")
    candidate_headers, _ = _signup(client, db_session, "ex-own-c@example.com", "candidate")
    foreign_job = _job(db_session, other)

    assert client.get(f"/api/v1/exports/jobs/{foreign_job.id}/applicants.xlsx", headers=headers).status_code == 404
    assert client.get(f"/api/v1/exports/jobs/{uuid.uuid4()}/applicants.xlsx", headers=headers).status_code == 404
    assert (
        client.get(f"/api/v1/exports/jobs/{foreign_job.id}/applicants.xlsx", headers=candidate_headers).status_code
        == 403
    )


@pytest.mark.unit
def test_exports_are_rate_limited_per_user(client: TestClient, db_session) -> None:
    headers, recruiter = _signup(client, db_session, "ex-rl@example.com", "recruiter")
    limiter = RecordingLimiter(allow=False)
    client.app.dependency_overrides[get_rate_limiter] = lambda: limiter

    first = client.get(f"/api/v1/exports/jobs/{uuid.uuid4()}/applicants.xlsx", headers=headers)
    second = client.get(f"/api/v1/exports/applications/{uuid.uuid4()}/scorecard.pdf", headers=headers)

    assert first.status_code == second.status_code == 429
    assert limiter.keys == [f"rl:export:{recruiter.id}"] * 2


# --------------------------- the PDF scorecard ---------------------------


@pytest.mark.unit
def test_scorecard_pdf_contains_the_explanation_and_the_arithmetic() -> None:
    data = build_scorecard_pdf(_scorecard())
    text = _pdf_text(data)

    assert data.startswith(b"%PDF-")
    for expected in ("Candidate scorecard", "Jane Doe", "Backend Engineer", "Skills match", "Semantic similarity"):
        assert expected in text
    assert "Kubernetes" in text  # the missing required skill
    assert "heuristic" in text  # the basis column is honest about weak factors
    assert "keyword count" in text
    # The contributions add up to 70.50 (24 + 15 + 10 + 12 + 5 + 4 + 0 + 0.5); the stored overall
    # was set to 71.00 on purpose, so both numbers must appear: the total is computed, not echoed.
    assert "70.50" in text
    assert "71.00" in text


@pytest.mark.unit
@pytest.mark.parametrize("name", ["\u7530\u4e2d \u592a\u90ce", "A" * 400])
def test_scorecard_survives_non_latin_names_and_very_long_tokens(name) -> None:
    data = build_scorecard_pdf(_scorecard(candidate_name=name))

    assert data.startswith(b"%PDF-")
    assert "Candidate scorecard" in _pdf_text(data)


@pytest.mark.unit
def test_scorecard_without_stored_weights_says_so_instead_of_guessing() -> None:
    data = build_scorecard_pdf(_scorecard(explanation={}))
    text = _pdf_text(data)

    assert data.startswith(b"%PDF-")
    assert "n/a" in text
    assert "No detail was stored" in text


@pytest.mark.unit
def test_pdf_download_headers_and_scope(client: TestClient, db_session) -> None:
    headers, recruiter = _signup(client, db_session, "pd-rec@example.com", "recruiter")
    _, other = _signup(client, db_session, "pd-other@example.com", "recruiter")
    candidate_headers, candidate = _signup(client, db_session, "pd-cand@example.com", "candidate", full_name="Jane Doe")
    application = _application(db_session, _job(db_session, recruiter), candidate, 71.0)
    unscored = _application(db_session, _job(db_session, recruiter), candidate, 0.0, scored=False)
    foreign = _application(db_session, _job(db_session, other), candidate, 50.0)

    response = client.get(f"/api/v1/exports/applications/{application.id}/scorecard.pdf", headers=headers)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == f'attachment; filename="scorecard-{application.id}.pdf"'
    assert response.headers["cache-control"] == "no-store"
    assert response.content.startswith(b"%PDF-")
    assert "Jane Doe" in _pdf_text(response.content)
    assert client.get(f"/api/v1/exports/applications/{unscored.id}/scorecard.pdf", headers=headers).status_code == 409
    assert client.get(f"/api/v1/exports/applications/{foreign.id}/scorecard.pdf", headers=headers).status_code == 404
    assert client.get(f"/api/v1/exports/applications/{uuid.uuid4()}/scorecard.pdf", headers=headers).status_code == 404
    assert (
        client.get(f"/api/v1/exports/applications/{application.id}/scorecard.pdf", headers=candidate_headers).status_code
        == 403
    )
