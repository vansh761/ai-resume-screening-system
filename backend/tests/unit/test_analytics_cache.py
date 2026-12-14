"""
Milestone 13: the versioned Redis cache, tested against a fake Redis client.
The real thing is covered in tests/integration/test_analytics_cache_redis.py.
"""

import uuid

import pytest
import redis

from app.services.analytics_cache import RedisAnalyticsCache


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, bytes] = {}
        self.ttls: dict[str, int | None] = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, ex=None):
        self.data[key] = value.encode() if isinstance(value, str) else value
        self.ttls[key] = ex

    def incr(self, key):
        value = int(self.data.get(key, b"0")) + 1
        self.data[key] = str(value).encode()
        return value


class BrokenRedis:
    def get(self, key):
        raise redis.exceptions.ConnectionError("redis is down")

    def set(self, key, value, ex=None):
        raise redis.exceptions.ConnectionError("redis is down")

    def incr(self, key):
        raise redis.exceptions.ConnectionError("redis is down")


def _counting(value: dict):
    calls = {"n": 0}

    def compute() -> dict:
        calls["n"] += 1
        return value

    return compute, calls


@pytest.mark.unit
def test_a_miss_computes_and_a_hit_does_not() -> None:
    cache = RedisAnalyticsCache(FakeRedis(), ttl_seconds=60)
    recruiter_id = uuid.uuid4()
    compute, calls = _counting({"total": 3})

    assert cache.get_or_compute(recruiter_id, "overview", compute) == {"total": 3}
    assert cache.get_or_compute(recruiter_id, "overview", compute) == {"total": 3}
    assert calls["n"] == 1


@pytest.mark.unit
def test_invalidating_makes_old_entries_unreadable() -> None:
    cache = RedisAnalyticsCache(FakeRedis(), ttl_seconds=60)
    recruiter_id = uuid.uuid4()
    compute, calls = _counting({"total": 3})

    cache.get_or_compute(recruiter_id, "overview", compute)
    cache.invalidate(recruiter_id)
    cache.get_or_compute(recruiter_id, "overview", compute)

    assert calls["n"] == 2


@pytest.mark.unit
def test_invalidating_one_recruiter_leaves_the_others_cached() -> None:
    cache = RedisAnalyticsCache(FakeRedis(), ttl_seconds=60)
    first, second = uuid.uuid4(), uuid.uuid4()
    compute_first, calls_first = _counting({"who": 1})
    compute_second, calls_second = _counting({"who": 2})

    cache.get_or_compute(first, "overview", compute_first)
    cache.get_or_compute(second, "overview", compute_second)
    cache.invalidate(first)
    cache.get_or_compute(first, "overview", compute_first)
    cache.get_or_compute(second, "overview", compute_second)

    assert calls_first["n"] == 2
    assert calls_second["n"] == 1


@pytest.mark.unit
def test_a_redis_outage_falls_back_to_computing() -> None:
    cache = RedisAnalyticsCache(BrokenRedis(), ttl_seconds=60)
    compute, calls = _counting({"total": 3})

    assert cache.get_or_compute(uuid.uuid4(), "overview", compute) == {"total": 3}
    assert calls["n"] == 1


@pytest.mark.unit
def test_a_redis_outage_never_breaks_invalidation() -> None:
    RedisAnalyticsCache(BrokenRedis(), ttl_seconds=60).invalidate(uuid.uuid4())  # must not raise


@pytest.mark.unit
def test_a_corrupt_entry_is_recomputed_and_overwritten() -> None:
    fake = FakeRedis()
    cache = RedisAnalyticsCache(fake, ttl_seconds=60)
    recruiter_id = uuid.uuid4()
    compute, calls = _counting({"total": 3})

    cache.get_or_compute(recruiter_id, "overview", compute)
    entry_key = next(key for key in fake.data if key.endswith(":overview"))
    fake.data[entry_key] = b"not json{"

    assert cache.get_or_compute(recruiter_id, "overview", compute) == {"total": 3}
    assert calls["n"] == 2
    assert cache.get_or_compute(recruiter_id, "overview", compute) == {"total": 3}
    assert calls["n"] == 2  # the repaired entry is served from the cache again


@pytest.mark.unit
def test_entries_are_stored_with_a_ttl() -> None:
    fake = FakeRedis()
    RedisAnalyticsCache(fake, ttl_seconds=60).get_or_compute(uuid.uuid4(), "overview", lambda: {"total": 3})

    assert list(fake.ttls.values()) == [60]
