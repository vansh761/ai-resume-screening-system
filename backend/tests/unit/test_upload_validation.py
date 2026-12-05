"""
Milestone 11: upload and schema input validation.

Most tests here are about what happens at the door, so they replace the
background dispatch with a no-op: no embeddings, no waiting.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select

import app.services.resume_service as resume_service_module
from app.core.config import settings
from app.models.resume import Resume
from app.schemas.job import JobCreate
from app.services.storage.local import LocalStorageBackend
from app.utils.filenames import MAX_FILENAME_LENGTH, sanitize_filename

DOCX_BYTES = b"PK\x03\x04" + b"0" * 32  # right signature; the content is irrelevant here
PDF_BYTES = b"%PDF-1.4\n" + b"0" * 32


@pytest.fixture()
def storage(monkeypatch, tmp_path) -> LocalStorageBackend:
    backend = LocalStorageBackend(base_dir=tmp_path / "uploads")
    monkeypatch.setattr(resume_service_module, "get_storage_backend", lambda: backend)
    return backend


@pytest.fixture()
def no_processing(monkeypatch) -> None:
    monkeypatch.setattr(resume_service_module, "dispatch_resume_processing", lambda resume_id: None)


def _candidate_headers(client: TestClient, email: str) -> dict:
    response = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": "supersecret123", "full_name": "Test User", "role": "candidate"},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _upload(client: TestClient, headers: dict, filename: str, content: bytes):
    return client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": (filename, content, "application/octet-stream")},
    )


# ------------------------- filename sanitizing -------------------------


@pytest.mark.unit
@pytest.mark.parametrize(
    "raw, expected",
    [
        ("resume.pdf", "resume.pdf"),
        ("../../etc/passwd.pdf", "passwd.pdf"),
        ("C:\\Users\\me\\resume.docx", "resume.docx"),
        ("re\x00sume\n.pdf", "resume.pdf"),
        (".hidden.pdf", "hidden.pdf"),
        ("..", ""),
        ("   ", ""),
        ("r\u00e9sum\u00e9.pdf", "r\u00e9sum\u00e9.pdf"),
    ],
)
def test_sanitize_filename(raw, expected) -> None:
    assert sanitize_filename(raw) == expected


@pytest.mark.unit
def test_sanitize_filename_handles_none() -> None:
    assert sanitize_filename(None) == ""


@pytest.mark.unit
def test_sanitize_filename_shortens_long_names_but_keeps_the_extension() -> None:
    result = sanitize_filename("a" * 300 + ".docx")
    assert len(result) <= MAX_FILENAME_LENGTH
    assert result.endswith(".docx")


# ------------------------- upload validation -------------------------


@pytest.mark.unit
def test_text_renamed_to_docx_is_rejected_before_anything_is_stored(client, db_session, storage) -> None:
    headers = _candidate_headers(client, "val-text-docx@example.com")

    response = _upload(client, headers, "resume.docx", b"just some plain text")

    assert response.status_code == 400
    assert "DOCX" in response.json()["detail"]
    assert db_session.scalar(select(func.count()).select_from(Resume)) == 0
    assert [p for p in storage.base_dir.rglob("*") if p.is_file()] == []


@pytest.mark.unit
def test_zip_renamed_to_pdf_is_rejected(client, storage) -> None:
    headers = _candidate_headers(client, "val-zip-pdf@example.com")
    assert _upload(client, headers, "resume.pdf", DOCX_BYTES).status_code == 400


@pytest.mark.unit
def test_pdf_with_leading_junk_bytes_is_accepted(client, storage, no_processing) -> None:
    headers = _candidate_headers(client, "val-pdf-junk@example.com")
    response = _upload(client, headers, "resume.pdf", b"\xef\xbb\xbf\n" + PDF_BYTES)
    assert response.status_code == 201


@pytest.mark.unit
def test_path_in_filename_is_stripped_and_the_file_stays_inside_storage(
    client, db_session, storage, no_processing
) -> None:
    headers = _candidate_headers(client, "val-path@example.com")

    response = _upload(client, headers, "../../evil.docx", DOCX_BYTES)

    assert response.status_code == 201
    assert response.json()["original_filename"] == "evil.docx"
    resume = db_session.get(Resume, uuid.UUID(response.json()["id"]))
    assert ".." not in resume.storage_path
    assert storage.exists(resume.storage_path)
    assert storage._resolve(resume.storage_path).is_relative_to(storage.base_dir.resolve())


@pytest.mark.unit
def test_oversized_upload_is_rejected_with_413(client, storage, monkeypatch) -> None:
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 1)
    headers = _candidate_headers(client, "val-big@example.com")

    response = _upload(client, headers, "big.docx", b"PK\x03\x04" + b"0" * (1024 * 1024))

    assert response.status_code == 413


@pytest.mark.unit
def test_very_long_filename_is_shortened_instead_of_overflowing_the_column(
    client, storage, no_processing
) -> None:
    headers = _candidate_headers(client, "val-long@example.com")

    response = _upload(client, headers, "a" * 300 + ".docx", DOCX_BYTES)

    assert response.status_code == 201
    name = response.json()["original_filename"]
    assert len(name) <= MAX_FILENAME_LENGTH
    assert name.endswith(".docx")


# ------------------------- job schema limits -------------------------


def _job(**overrides) -> JobCreate:
    data = {"title": "Backend Engineer", "description": "Build and run backend services."}
    data.update(overrides)
    return JobCreate(**data)


@pytest.mark.unit
@pytest.mark.parametrize(
    "overrides",
    [
        {"department": "d" * 101},
        {"location": "l" * 256},
        {"description": "x" * 20_001},
        {"required_skills": ["Python"] * 51},
        {"preferred_skills": ["s" * 101]},
        {"required_skills": [""]},
    ],
)
def test_job_create_rejects_out_of_range_fields(overrides) -> None:
    with pytest.raises(ValidationError):
        _job(**overrides)


@pytest.mark.unit
def test_job_create_accepts_values_at_the_limits() -> None:
    job = _job(department="d" * 100, location="l" * 255, required_skills=["s" * 100] * 50)
    assert len(job.required_skills) == 50
