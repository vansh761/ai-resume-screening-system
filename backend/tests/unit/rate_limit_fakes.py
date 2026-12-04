"""Fake rate limiters for tests (no Redis needed)."""

import math
import time

from app.services.rate_limiter import RateLimitResult


class AllowAllLimiter:
    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        return RateLimitResult(allowed=True, count=1, limit=limit, retry_after_seconds=0)


class DenyAllLimiter:
    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        return RateLimitResult(allowed=False, count=limit + 1, limit=limit, retry_after_seconds=30)


class RecordingLimiter:
    """Records every key it is asked about; allows or denies everything."""

    def __init__(self, allow: bool) -> None:
        self.allow = allow
        self.keys: list[str] = []

    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        self.keys.append(key)
        return RateLimitResult(allowed=self.allow, count=1, limit=limit, retry_after_seconds=30)


class InMemoryFixedWindowLimiter:
    """Counts hits per key inside a window, like the real limiter but in-process."""

    def __init__(self, clock=time.monotonic) -> None:
        self._clock = clock
        self._windows: dict[str, tuple[float, int]] = {}

    def hit(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        now = self._clock()
        start, count = self._windows.get(key, (now, 0))
        if now - start >= window_seconds:
            start, count = now, 0
        count += 1
        self._windows[key] = (start, count)
        retry_after = max(1, math.ceil(window_seconds - (now - start)))
        return RateLimitResult(allowed=count <= limit, count=count, limit=limit, retry_after_seconds=retry_after)
