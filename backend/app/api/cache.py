"""
FastAPI dependency for the analytics cache.

Endpoints take `cache: AnalyticsCache = Depends(get_analytics_cache)`, so tests can
replace it with an in-memory fake (see tests/unit/conftest.py) and never need Redis.
"""

from app.services.analytics_cache import AnalyticsCache, get_redis_analytics_cache


def get_analytics_cache() -> AnalyticsCache:
    return get_redis_analytics_cache()
