"""
Versioned Redis cache for analytics (Milestone 13).

Why versioned keys instead of deleting entries
-----------------------------------------------
Each recruiter has a version counter in Redis. Cached entries are stored under
keys that contain the version that was current when they were computed.
Invalidation is a single INCR: the counter moves on, and every entry written
under the old number simply stops being read (it expires on its own after the
TTL). That means:
  - one cheap, atomic operation invalidates every cached number for a recruiter
    (the overview and every per-job page), with no key scanning or deleting;
  - a slow request that started computing before an invalidation can't poison
    the cache: it stores its result under the OLD version, which no reader
    will ever look at again.

Version counters have no expiry. If one expired and restarted at 0, an old
entry from version 0 could briefly become readable again. They are a few bytes
per recruiter, so keeping them is cheaper than reasoning about that race.

Failure policy: fail open, like the rate limiter. If Redis is unreachable, a
read becomes a miss (the numbers are computed from Postgres), a store is
skipped, and an invalidation is logged and dropped. The TTL bounds how stale an
entry can get if an invalidation is ever lost.

Deliberate limits: invalidation is called by the API endpoints that change the
numbers (job created, job status changed, application submitted), not by the
services, so data written by other paths (scripts, a worker) shows up only
after the TTL.
"""

import json
import uuid
from functools import lru_cache
from typing import Callable, Protocol

import redis

from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class AnalyticsCache(Protocol):
    def get_or_compute(self, recruiter_id: uuid.UUID, name: str, compute: Callable[[], dict]) -> dict: ...

    def invalidate(self, recruiter_id: uuid.UUID) -> None: ...


class RedisAnalyticsCache:
    def __init__(self, client, ttl_seconds: int) -> None:
        self._client = client
        self._ttl = ttl_seconds

    @staticmethod
    def _version_key(recruiter_id: uuid.UUID) -> str:
        return f"analytics:ver:{recruiter_id}"

    def get_or_compute(self, recruiter_id: uuid.UUID, name: str, compute: Callable[[], dict]) -> dict:
        key: str | None = None
        try:
            raw_version = self._client.get(self._version_key(recruiter_id))
            version = int(raw_version) if raw_version else 0
            key = f"analytics:{recruiter_id}:{version}:{name}"
            cached = self._client.get(key)
        except redis.exceptions.RedisError as exc:
            logger.warning(f"Analytics cache unavailable, computing directly: {exc}")
            key = None
        else:
            if cached is not None:
                try:
                    return json.loads(cached)
                except ValueError:
                    logger.warning(f"Corrupt analytics cache entry {key}; recomputing and overwriting it")

        value = compute()

        if key is not None:
            try:
                self._client.set(key, json.dumps(value), ex=self._ttl)
            except redis.exceptions.RedisError as exc:
                logger.warning(f"Could not store analytics cache entry: {exc}")
        return value

    def invalidate(self, recruiter_id: uuid.UUID) -> None:
        try:
            self._client.incr(self._version_key(recruiter_id))
        except redis.exceptions.RedisError as exc:
            logger.warning(f"Analytics cache invalidation dropped (entries expire after the TTL): {exc}")


@lru_cache
def get_redis_analytics_cache() -> RedisAnalyticsCache:
    url = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.ANALYTICS_REDIS_DB}"
    # Short timeouts: without them a dead Redis would hang every request
    # instead of failing open quickly.
    client = redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)
    return RedisAnalyticsCache(client, settings.ANALYTICS_CACHE_TTL_SECONDS)
