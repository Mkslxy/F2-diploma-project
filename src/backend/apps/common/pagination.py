"""Pagination helpers matching OpenAPI Paginated* contract."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet
from rest_framework.request import Request

from apps.common.exceptions import InvalidDTOError


def parse_pagination_params(request: Request, default_limit: int = 20) -> tuple[int, int]:
    """Parse and validate `page` (>= 1) and `limit` (1..100) query parameters."""
    raw_page = request.query_params.get("page", "1")
    raw_limit = request.query_params.get("limit", str(default_limit))
    try:
        page = int(raw_page)
        limit = int(raw_limit)
    except (TypeError, ValueError) as exc:
        raise InvalidDTOError(
            "Параметри page та limit повинні бути цілими числами.",
            details={"page": raw_page, "limit": raw_limit},
        ) from exc

    if page < 1 or limit < 1 or limit > 100:
        raise InvalidDTOError(
            "Порушено межі пагінації: page >= 1, 1 <= limit <= 100.",
            details={"page": page, "limit": limit},
        )
    return page, limit


def paginate_items(
    items_or_qs: QuerySet[Any] | list[Any],
    page: int,
    limit: int,
    serializer_fn: Any,
) -> dict[str, Any]:
    """Slice queryset or sequence and serialize into {items, total, page, limit}."""
    offset = (page - 1) * limit
    if isinstance(items_or_qs, QuerySet):
        total = items_or_qs.count()
        batch = list(items_or_qs[offset : offset + limit])
    else:
        total = len(items_or_qs)
        batch = items_or_qs[offset : offset + limit]

    return {
        "items": serializer_fn(batch),
        "total": total,
        "page": page,
        "limit": limit,
    }
