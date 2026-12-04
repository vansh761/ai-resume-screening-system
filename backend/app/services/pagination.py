"""
Framework-agnostic pagination helper.

Offset/limit pagination, deliberately: the API returns a total so a
client can render "page 3 of 12", and at this system's size (hundreds
to low thousands of rows per list) the cost of OFFSET is negligible.
Known limits: the database still walks past `offset` rows (slow on very
large tables), and rows inserted or deleted between two page requests
can shift items across a page boundary. Keyset (cursor) pagination
fixes both and is the upgrade path if a list grows large; it gives up
"jump to page N" and cheap totals.

Every paginated query MUST have a deterministic ORDER BY ending in a
unique column (we add the primary key). Without that, the database may
return equal-sorted rows in a different order on each call, so a row
can show up on two pages or on none.
"""

from dataclasses import dataclass

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class PageParams:
    limit: int
    offset: int


def paginate_query(db: Session, stmt: Select, params: PageParams) -> tuple[list, int]:
    """
    Runs `stmt` twice: once to count every matching row, once to fetch
    just the requested slice. Returns (items, total).

    The count wraps the original statement as a subquery (with ORDER BY
    removed, since ordering doesn't change a count), so any WHERE or
    JOIN on the statement is counted exactly as it is fetched.
    """
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    items = list(db.execute(stmt.limit(params.limit).offset(params.offset)).scalars().all())
    return items, total
