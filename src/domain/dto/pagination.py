"""Standard pagination envelope used by list endpoints.

Every list endpoint should wrap its items in :class:`PageEnvelope` so the
shape is stable across the API:

    {
        "items":       [...],
        "limit":       50,
        "offset":      0,
        "total":       None,        # filled in only when a count is cheap
        "next_offset": 50 | None,   # None when the page is not full
    }

``total`` is optional: populating it requires a second ``COUNT(*)`` query,
which we intentionally skip by default. A ``CountTasks`` XML query exists
and could be wired in later via a ``count_total: bool`` flag on the query.
"""

from __future__ import annotations

from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class PageEnvelope(BaseModel, Generic[T]):
    """Generic page envelope parameterised on the item type."""

    model_config = ConfigDict(from_attributes=True)

    items: list[T]
    limit: int
    offset: int
    total: Optional[int] = None
    next_offset: Optional[int] = None

    @classmethod
    def build(
        cls,
        items: list[T],
        *,
        limit: int,
        offset: int,
        total: int | None = None,
    ) -> "PageEnvelope[T]":
        """Helper that computes ``next_offset`` from page fullness.

        ``next_offset`` is only set when the returned page is at capacity
        (``len(items) == limit``) — otherwise we know we've hit the end
        and surface ``None`` so the client stops paginating.
        """
        next_offset = offset + limit if len(items) >= limit else None
        return cls(
            items=items,
            limit=limit,
            offset=offset,
            total=total,
            next_offset=next_offset,
        )
