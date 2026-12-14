"""
Real-Redis tests for the analytics cache.

Run by file path only:
    docker compose exec -T backend pytest -m integration tests/integration/test_analytics_cache_redis.py

Uses Redis DB `ANALYTICS_REDIS_DB` and deletes only the keys of the random
recruiter ids it creates.
"""

import uuid

import pytest
import redis

from app.core.config import settings
from app.services.analytics_cache import RedisAnalyticsCache

TTL = 30


@pytest.fixture()
def redis_client():
    client = redis.Redis(
        host=settings.REDIS_HOST, port=settings.REDIS_PORT,
        db=settings.ANALYTICS_REDIS_DB, socket_connect_timeout=2,
    )
    try:
        client.ping()
    except redis.exceptions.RedisError as exc:
        pytest.skip(f"Redis not reachable: {exc}")
    return client


@pytest.fixture()
def recruiter_id(redis_client):
    rid = uuid.uuid4()
    yield rid
    for key in redis_client.scan_iter(f"analytics:*{rid}*"):
        redis_client.delete(key)


@pytest.mark.integration
def test_entries_are_served_from_redis_and_expire(redis_client, recruiter_id) -> None:
    cache = RedisAnalyticsCache(redis_client, ttl_seconds=TTL)
    calls = {"n": 0}

    def compute() -> dict:
        calls["n"] += 1
        return {"total": 3, "average": 61.5, "tags": ["a", "b"], "nothing": None}

    first = cache.get_or_compute(recruiter_id, "overview", compute)
    second = cache.get_or_compute(recruiter_id, "overview", compute)

    assert first == second == {"total": 3, "average": 61.5, "tags": ["a", "b"], "nothing": None}
    assert calls["n"] == 1
    keys = list(redis_client.scan_iter(f"analytics:{recruiter_id}:*"))
    assert len(keys) == 1
    assert 0 < redis_client.ttl(keys[0]) <= TTL


@pytest.mark.integration
def test_invalidate_bumps_the_version_in_redis(redis_client, recruiter_id) -> None:
    cache = RedisAnalyticsCache(redis_client, ttl_seconds=TTL)
    calls = {"n": 0}

    def compute() -> dict:
        calls["n"] += 1
        return {"n": calls["n"]}

    assert cache.get_or_compute(recruiter_id, "overview", compute) == {"n": 1}
    cache.invalidate(recruiter_id)

    assert redis_client.get(f"analytics:ver:{recruiter_id}") == b"1"
    assert cache.get_or_compute(recruiter_id, "overview", compute) == {"n": 2}


@pytest.mark.integration
def test_recruiters_are_isolated(redis_client, recruiter_id) -> None:
    other_id = uuid.uuid4()
    cache = RedisAnalyticsCache(redis_client, ttl_seconds=TTL)
    try:
        cache.get_or_compute(recruiter_id, "overview", lambda: {"who": "first"})
        cache.get_or_compute(other_id, "overview", lambda: {"who": "second"})
        cache.invalidate(recruiter_id)

        assert cache.get_or_compute(other_id, "overview", lambda: {"who": "recomputed"}) == {"who": "second"}
    finally:
        for key in redis_client.scan_iter(f"analytics:*{other_id}*"):
            redis_client.delete(key)
