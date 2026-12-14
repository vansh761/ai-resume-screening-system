"""Fake analytics caches for tests (no Redis needed)."""

import json
import uuid
from typing import Callable


class PassThroughCache:
    """Never caches. The default for every test that isn't about caching."""

    def get_or_compute(self, recruiter_id: uuid.UUID, name: str, compute: Callable[[], dict]) -> dict:
        return compute()

    def invalidate(self, recruiter_id: uuid.UUID) -> None:
        pass


class InMemoryAnalyticsCache:
    """
    Versioned like the Redis cache, and records what happened. Stored values go
    through a JSON round trip, exactly as they would in Redis, so a result that
    isn't JSON-safe fails here rather than in production.
    """

    def __init__(self) -> None:
        self.store: dict[tuple, str] = {}
        self.versions: dict[uuid.UUID, int] = {}
        self.computes = 0
        self.invalidations: list[uuid.UUID] = []

    def get_or_compute(self, recruiter_id: uuid.UUID, name: str, compute: Callable[[], dict]) -> dict:
        key = (recruiter_id, self.versions.get(recruiter_id, 0), name)
        if key in self.store:
            return json.loads(self.store[key])
        self.computes += 1
        value = compute()
        self.store[key] = json.dumps(value)
        return json.loads(self.store[key])

    def invalidate(self, recruiter_id: uuid.UUID) -> None:
        self.versions[recruiter_id] = self.versions.get(recruiter_id, 0) + 1
        self.invalidations.append(recruiter_id)
