"""
Rate-limit dependencies for FastAPI routes.

Usage (in a route decorator):
    dependencies=[Depends(rate_limit_by_ip("login", limit=10, window_seconds=60))]
    dependencies=[Depends(rate_limit_by_user("upload", limit=10, window_seconds=60))]

The limiter itself is injected through `get_rate_limiter`, so tests can
override it with an in-memory fake and never need Redis.

Client IP comes from `request.client.host`. We never read X-Forwarded-For
ourselves because clients can forge it; behind a real reverse proxy,
configure uvicorn's forwarded-IP trust so `client.host` is the real address.
"""

from typing import Callable

from fastapi import Depends, HTTPException, Request, status

from app.api.deps import get_current_user
from app.core.config import settings
from app.models.user import User
from app.services.rate_limiter import RateLimiter, get_redis_limiter


def get_rate_limiter() -> RateLimiter:
    return get_redis_limiter()


def _enforce(limiter: RateLimiter, scope: str, identity: str, limit: int, window_seconds: int) -> None:
    if not settings.RATE_LIMIT_ENABLED:
        return
    result = limiter.hit(f"rl:{scope}:{identity}", limit, window_seconds)
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many requests. Try again in {result.retry_after_seconds} seconds.",
            headers={"Retry-After": str(result.retry_after_seconds)},
        )


def rate_limit_by_ip(scope: str, limit: int, window_seconds: int) -> Callable[..., None]:
    def dependency(request: Request, limiter: RateLimiter = Depends(get_rate_limiter)) -> None:
        ip = request.client.host if request.client else "unknown"
        _enforce(limiter, scope, ip, limit, window_seconds)

    return dependency


def rate_limit_by_user(scope: str, limit: int, window_seconds: int) -> Callable[..., None]:
    def dependency(
        user: User = Depends(get_current_user),
        limiter: RateLimiter = Depends(get_rate_limiter),
    ) -> None:
        _enforce(limiter, scope, str(user.id), limit, window_seconds)

    return dependency
