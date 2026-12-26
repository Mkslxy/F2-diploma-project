"""Redis Hold Slot Manager implementing ADR-001 (SET NX EX 420, 500ms timeout -> 503)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from django.conf import settings
from redis.exceptions import RedisError

from apps.common.exceptions import ConflictError, ServiceUnavailableError
from apps.common.redis_client import get_lock_redis


class HoldSlotManager:
    """Manage atomic in-memory soft locks on schedule slots."""

    @staticmethod
    def _hold_key(slot_id: Any) -> str:
        return f"slot:{slot_id}:hold"

    @classmethod
    def acquire_hold(cls, slot_id: Any, patient_id: Any) -> tuple[datetime, int]:
        ttl = int(getattr(settings, "HOLD_SLOT_TTL_SECONDS", 420))
        key = cls._hold_key(slot_id)
        try:
            acquired = get_lock_redis().set(key, str(patient_id), nx=True, ex=ttl)
        except RedisError as exc:
            raise ServiceUnavailableError(
                "Сервіс тимчасового бронювання перевантажений. Спробуйте через хвилину.",
                error_code="REDIS_UNAVAILABLE",
            ) from exc

        if not acquired:
            raise ConflictError(
                "Слот уже зарезервовано або заброньовано іншим користувачем.",
                error_code="CONFLICT_SLOT_HELD",
            )

        expires_at = datetime.now(UTC) + timedelta(seconds=ttl)
        return expires_at, ttl

    @classmethod
    def verify_hold(cls, slot_id: Any, patient_id: Any) -> int:
        key = cls._hold_key(slot_id)
        try:
            client = get_lock_redis()
            holder = client.get(key)
            remaining_ttl = int(client.ttl(key))
        except RedisError as exc:
            raise ServiceUnavailableError(
                "Неможливо перевірити резерв слота через тимчасову недоступність Redis.",
                error_code="REDIS_UNAVAILABLE",
            ) from exc

        if holder != str(patient_id) or remaining_ttl <= 0:
            raise ConflictError(
                "Термін утримання слота закінчився або слот утримується іншим пацієнтом.",
                error_code="HOLD_EXPIRED",
            )
        return remaining_ttl

    @classmethod
    def extend_hold(cls, slot_id: Any, extra_seconds: int = 300) -> None:
        key = cls._hold_key(slot_id)
        try:
            get_lock_redis().expire(key, extra_seconds)
        except RedisError:
            pass

    @classmethod
    def release_hold(cls, slot_id: Any) -> None:
        key = cls._hold_key(slot_id)
        try:
            get_lock_redis().delete(key)
        except RedisError:
            pass

    @classmethod
    def get_active_holds(cls, slot_ids: list[Any]) -> dict[str, datetime]:
        """Batch-check Redis hold keys so slot listings reflect active Soft Locks in real time."""
        if not slot_ids:
            return {}
        keys = [cls._hold_key(sid) for sid in slot_ids]
        now = datetime.now(UTC)
        active: dict[str, datetime] = {}
        try:
            client = get_lock_redis()
            pipe = client.pipeline()
            for key in keys:
                pipe.ttl(key)
            ttls = pipe.execute()
            for sid, ttl in zip(slot_ids, ttls, strict=True):
                if isinstance(ttl, int) and ttl > 0:
                    active[str(sid)] = now + timedelta(seconds=ttl)
        except RedisError:
            # Degrade gracefully on read if Redis is temporarily slow
            return {}
        return active
