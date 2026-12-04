"""
HTTP-facing pagination: the `limit`/`offset` query parameters (with
bounds enforced by FastAPI, so bad values get a 422 automatically) and
the response envelope shared by every paginated endpoint.

The maximum page size matters for safety as much as for performance:
without it, `?limit=1000000` would let one request pull an entire table.
"""

from typing import Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel

from app.core.config import settings
from app.services.pagination import PageParams

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


def page_params(
    limit: int = Query(
        default=settings.DEFAULT_PAGE_SIZE,
        ge=1,
        le=settings.MAX_PAGE_SIZE,
        description="Maximum number of items to return.",
    ),
    offset: int = Query(default=0, ge=0, description="Number of items to skip."),
) -> PageParams:
    return PageParams(limit=limit, offset=offset)
