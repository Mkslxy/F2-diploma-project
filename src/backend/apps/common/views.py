"""Health check endpoint verifying PostgreSQL and Redis liveness."""

from __future__ import annotations

from django.db import connection
from django.utils import timezone
from redis.exceptions import RedisError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.common.redis_client import get_lock_redis


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request: Request) -> Response:
    pg_status = "up"
    redis_status = "up"

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        pg_status = "down"

    try:
        if not get_lock_redis().ping():
            redis_status = "down"
    except (RedisError, Exception):
        redis_status = "down"

    if pg_status == "up" and redis_status == "up":
        return Response(
            {
                "status": "ok",
                "postgres": pg_status,
                "redis": redis_status,
                "timestamp": timezone.now().isoformat(),
            },
            status=200,
        )

    return Response(
        {
            "error_code": "SERVICE_UNAVAILABLE",
            "message": "Один або кілька критичних інфраструктурних вузлів недоступні.",
            "details": {"postgres": pg_status, "redis": redis_status},
        },
        status=503,
    )
