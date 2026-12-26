"""Application-level Redis rate limiting middleware (100 req/min general, 10 req/min auth)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.http import JsonResponse
from redis.exceptions import RedisError

from apps.common.redis_client import get_lock_redis


def extract_client_ip(request: Any) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return str(forwarded.split(",")[0].strip())
    return str(request.META.get("REMOTE_ADDR") or "127.0.0.1")


class RateLimitMiddleware:
    """Protect auth and API routes against brute-force and volumetric bursts."""

    def __init__(self, get_response: Any) -> None:
        self.get_response = get_response

    def __call__(self, request: Any) -> Any:
        if not getattr(settings, "RATE_LIMIT_ENABLED", True):
            return self.get_response(request)

        if getattr(settings, "TESTING", False) and not request.META.get("HTTP_X_ENABLE_RATELIMIT"):
            return self.get_response(request)

        path = request.path or ""
        if not path.startswith("/api/"):
            return self.get_response(request)

        ip = extract_client_ip(request)
        if path.rstrip("/") == "/api/v1/auth/token":
            limit = int(getattr(settings, "RATE_LIMIT_AUTH_PER_MIN", 10))
            bucket = f"ratelimit:auth:{ip}"
        else:
            limit = int(getattr(settings, "RATE_LIMIT_GENERAL_PER_MIN", 100))
            bucket = f"ratelimit:api:{ip}"

        try:
            client = get_lock_redis()
            count = client.incr(bucket)
            if count == 1:
                client.expire(bucket, 60)
            if count > limit:
                return JsonResponse(
                    {
                        "error_code": "RATE_LIMIT_EXCEEDED",
                        "message": "Перевищено ліміт запитів. Спробуйте пізніше.",
                    },
                    status=429,
                )
        except RedisError:
            # Fail open on rate limiter so Nginx/DB availability isn't masked by cache hiccups
            pass

        return self.get_response(request)
