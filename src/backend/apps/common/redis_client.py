"""Redis client adapter with strict 500ms timeout and test double injection."""

from __future__ import annotations

from typing import Any

import redis
from django.conf import settings

_lock_client: Any = None
_cache_client: Any = None


def set_redis_clients_for_tests(lock_client: Any = None, cache_client: Any = None) -> None:
    """Override Redis clients (e.g., FakeRedis) during isolated test runs."""
    global _lock_client, _cache_client
    _lock_client = lock_client
    _cache_client = cache_client


def get_lock_redis() -> redis.Redis[str]:
    """Return Redis client dedicated to atomic Hold Slot locks and token revocations."""
    global _lock_client
    if _lock_client is not None:
        return _lock_client

    timeout = float(getattr(settings, "REDIS_SOCKET_TIMEOUT_SECONDS", 0.5))
    _lock_client = redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=settings.REDIS_LOCK_DB,
        socket_timeout=timeout,
        socket_connect_timeout=timeout,
        decode_responses=True,
    )
    return _lock_client


def get_cache_redis() -> redis.Redis[str]:
    """Return Redis client dedicated to pre-aggregated analytics cache."""
    global _cache_client
    if _cache_client is not None:
        return _cache_client

    timeout = float(getattr(settings, "REDIS_SOCKET_TIMEOUT_SECONDS", 0.5))
    _cache_client = redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=settings.REDIS_CACHE_DB,
        socket_timeout=timeout,
        socket_connect_timeout=timeout,
        decode_responses=True,
    )
    return _cache_client
