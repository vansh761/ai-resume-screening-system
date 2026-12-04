"""
Fixed-window rate limiter backed by Redis.

Why one Lua script: INCR then EXPIRE as two commands is not atomic. If
the process dies between them the counter has no expiry and that client
is blocked forever. Redis runs a Lua script as one atomic unit, so the
increment and the expiry can never diverge. The script also repairs a
counter that somehow lacks a TTL.

Known limits, stated plainly:
- Fixed windows allow a burst at a window boundary (N requests at the
  end of one window plus N at the start of the next). A sliding window
  fixes that at the cost of more memory per key.
- Fail-open: if Redis is unreachable the request is allowed and a
  warning is logged. A Redis outage should not lock everyone out of
  login; the price is that an attacker who can take Redis down loses
  the protection. Pass fail_open=False to deny instead.
"""

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import redis

from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)

_FIXED_WINDOW_LUA = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('PEXPIRE', KEYS[1], ARGV[1])
end
local ttl = redis.call('PTTL', KEYS[1])
if ttl < 0 then
  redis.call('PEXPIRE', KEYS[1], ARGV[1])
  ttl = tonumber(ARGV[1])
end
return {current, ttl}
"""


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    count: int
    limit: int
    retry_after_seconds: int


class RateLimiter(Protocol):
    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitResult: ...


class RedisFixedWindowLimiter:
    def __init__(self, client, fail_open: bool = True) -> None:
        self._script = client.register_script(_FIXED_WINDOW_LUA)
        self._fail_open = fail_open

    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        try:
            count, ttl_ms = self._script(keys=[key], args=[window_seconds * 1000])
        except redis.exceptions.RedisError as exc:
            logger.warning(f"Rate limiter unavailable ({'allowing' if self._fail_open else 'denying'}): {exc}")
            if self._fail_open:
                return RateLimitResult(allowed=True, count=0, limit=limit, retry_after_seconds=0)
            return RateLimitResult(allowed=False, count=0, limit=limit, retry_after_seconds=1)

        return RateLimitResult(
            allowed=count <= limit,
            count=count,
            limit=limit,
            retry_after_seconds=max(1, math.ceil(ttl_ms / 1000)),
        )


@lru_cache
def get_redis_limiter() -> RedisFixedWindowLimiter:
    url = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.RATE_LIMIT_REDIS_DB}"
    # Short timeouts: without them a dead Redis would hang every request
    # instead of failing open quickly.
    client = redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)
    return RedisFixedWindowLimiter(client, fail_open=True)
