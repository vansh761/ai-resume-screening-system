"""
Milestone 11: rate limiting (unit tests, no Redis).

The real Redis behaviour (atomicity, TTL, expiry) is covered separately
in tests/integration/test_rate_limiter_redis.py.
"""

import pytest
import redis
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.rate_limit import get_rate_limiter
from app.core.config import settings
from app.models.resume import Resume
from app.services.rate_limiter import RedisFixedWindowLimiter
from tests.unit.rate_limit_fakes import DenyAllLimiter, InMemoryFixedWindowLimiter, RecordingLimiter


def _use_limiter(client: TestClient, limiter) -> None:
    client.app.dependency_overrides[get_rate_limiter] = lambda: limiter


def _signup(client: TestClient, email: str, role: str) -> dict:
    response = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": "supersecret123", "full_name": "Test User", "role": role},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


LOGIN_BODY = {"email": "nobody@example.com", "password": "wrongpassword"}


@pytest.mark.unit
def test_login_is_blocked_after_ten_attempts_with_retry_after(client: TestClient) -> None:
    _use_limiter(client, InMemoryFixedWindowLimiter())

    statuses = [client.post("/api/v1/auth/login", json=LOGIN_BODY).status_code for _ in range(11)]
    assert statuses == [401] * 10 + [429]

    blocked = client.post("/api/v1/auth/login", json=LOGIN_BODY)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1


@pytest.mark.unit
def test_signup_is_blocked_after_ten_attempts(client: TestClient) -> None:
    _use_limiter(client, InMemoryFixedWindowLimiter())
    payload = {"email": "rl-signup@example.com", "password": "supersecret123", "full_name": "T", "role": "candidate"}

    # First creates the account (201); the next nine hit the cheap "already exists" path (409).
    statuses = [client.post("/api/v1/auth/signup", json=payload).status_code for _ in range(11)]
    assert statuses == [201] + [409] * 9 + [429]


@pytest.mark.unit
def test_upload_limit_is_per_user_and_runs_before_any_processing(client: TestClient, db_session) -> None:
    headers_a = _signup(client, "rl-user-a@example.com", "candidate")
    headers_b = _signup(client, "rl-user-b@example.com", "candidate")
    id_a = client.get("/api/v1/users/me", headers=headers_a).json()["id"]
    id_b = client.get("/api/v1/users/me", headers=headers_b).json()["id"]

    limiter = RecordingLimiter(allow=False)
    _use_limiter(client, limiter)

    for headers in (headers_a, headers_b):
        response = client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": ("r.docx", b"x", "application/octet-stream")},
        )
        assert response.status_code == 429

    assert limiter.keys == [f"rl:upload:{id_a}", f"rl:upload:{id_b}"]
    assert db_session.scalar(select(func.count()).select_from(Resume)) == 0


@pytest.mark.unit
def test_search_limit_is_per_user(client: TestClient) -> None:
    headers = _signup(client, "rl-recruiter@example.com", "recruiter")
    user_id = client.get("/api/v1/users/me", headers=headers).json()["id"]

    limiter = RecordingLimiter(allow=False)
    _use_limiter(client, limiter)

    response = client.post(
        "/api/v1/search/resumes",
        headers=headers,
        json={"job_description": "Looking for a backend engineer with API experience", "top_k": 5},
    )
    assert response.status_code == 429
    assert limiter.keys == [f"rl:search:{user_id}"]


@pytest.mark.unit
def test_limits_can_be_disabled(client: TestClient, monkeypatch) -> None:
    _use_limiter(client, DenyAllLimiter())
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", False)

    response = client.post("/api/v1/auth/login", json=LOGIN_BODY)
    assert response.status_code == 401  # reached the handler; not blocked


class _BrokenClient:
    """Stands in for a Redis client whose script call always fails."""

    def register_script(self, lua: str):
        def broken(keys, args):
            raise redis.exceptions.ConnectionError("redis is down")

        return broken


@pytest.mark.unit
def test_redis_outage_fails_open_by_default_and_closed_when_asked() -> None:
    open_result = RedisFixedWindowLimiter(_BrokenClient()).hit("k", 5, 60)
    assert open_result.allowed is True

    closed_result = RedisFixedWindowLimiter(_BrokenClient(), fail_open=False).hit("k", 5, 60)
    assert closed_result.allowed is False
    assert closed_result.retry_after_seconds >= 1
