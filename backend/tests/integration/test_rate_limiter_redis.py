"""
Real-Redis tests for the rate limiter's Lua script.

Run by file path only:
    docker compose exec -T backend pytest -m integration tests/integration/test_rate_limiter_redis.py

These use Redis DB `RATE_LIMIT_REDIS_DB` and keys under `rl:test:`, and
delete only those keys afterwards.
"""

import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
import redis

from app.core.config import settings
from app.services.rate_limiter import RedisFixedWindowLimiter


@pytest.fixture()
def redis_client():
    client = redis.Redis(
        host=settings.REDIS_HOST, port=settings.REDIS_PORT,
        db=settings.RATE_LIMIT_REDIS_DB, socket_connect_timeout=2,
    )
    try:
        client.ping()
    except redis.exceptions.RedisError as exc:
        pytest.skip(f"Redis not reachable: {exc}")
    yield client
    for key in client.scan_iter("rl:test:*"):
        client.delete(key)


@pytest.fixture()
def key() -> str:
    return f"rl:test:{uuid.uuid4().hex}"


@pytest.mark.integration
def test_allows_up_to_limit_then_blocks_and_sets_a_ttl(redis_client, key) -> None:
    limiter = RedisFixedWindowLimiter(redis_client)
    results = [limiter.hit(key, 3, 30) for _ in range(4)]

    assert [r.allowed for r in results] == [True, True, True, False]
    assert [r.count for r in results] == [1, 2, 3, 4]
    assert 1 <= results[-1].retry_after_seconds <= 30
    assert redis_client.pttl(key) > 0  # a key without a TTL would leak and block forever


@pytest.mark.integration
def test_window_expires_and_the_count_starts_over(redis_client, key) -> None:
    limiter = RedisFixedWindowLimiter(redis_client)
    assert limiter.hit(key, 1, 2).allowed is True
    assert limiter.hit(key, 1, 2).allowed is False

    time.sleep(2.5)

    after = limiter.hit(key, 1, 2)
    assert after.allowed is True
    assert after.count == 1


@pytest.mark.integration
def test_concurrent_requests_never_exceed_the_limit(redis_client, key) -> None:
    limiter = RedisFixedWindowLimiter(redis_client)
    with ThreadPoolExecutor(max_workers=25) as pool:
        results = list(pool.map(lambda _: limiter.hit(key, 5, 30), range(25)))

    assert sum(r.allowed for r in results) == 5


@pytest.mark.integration
def test_a_counter_without_a_ttl_is_repaired(redis_client, key) -> None:
    """Simulates a crash between INCR and EXPIRE in a non-atomic limiter."""
    redis_client.set(key, 100)
    assert redis_client.pttl(key) == -1

    result = RedisFixedWindowLimiter(redis_client).hit(key, 5, 30)

    assert result.allowed is False
    assert redis_client.pttl(key) > 0
