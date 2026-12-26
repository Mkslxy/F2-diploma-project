"""Analytics query services with Redis caching (TTL=1800s), heatmaps, and No-Show reports."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from typing import Any

from django.conf import settings
from django.db.models import Count, Q
from redis.exceptions import RedisError

from apps.accounts.models import User, UserRole
from apps.analytics.models import WorkloadMetric
from apps.common.exceptions import ForbiddenError
from apps.common.redis_client import get_cache_redis
from apps.scheduling.models import Appointment, AppointmentStatus, ScheduleSlot, SlotStatus


class AnalyticsService:
    @staticmethod
    def _cache_get(key: str) -> Any | None:
        try:
            raw = get_cache_redis().get(key)
            if raw:
                return json.loads(raw)
        except (RedisError, ValueError):
            return None
        return None

    @staticmethod
    def _cache_set(key: str, payload: Any) -> None:
        ttl = int(getattr(settings, "ANALYTICS_CACHE_TTL_SECONDS", 1800))
        try:
            get_cache_redis().set(key, json.dumps(payload), ex=ttl)
        except RedisError:
            pass

    @classmethod
    def get_workload_metrics(
        cls,
        user: User,
        start_date: date,
        end_date: date,
        doctor_id: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict[str, Any]:
        if user.role == UserRole.DOCTOR:
            doctor = getattr(user, "doctor_profile", None)
            if not doctor:
                raise ForbiddenError("Профіль лікаря не знайдено.")
            if doctor_id and str(doctor.id) != str(doctor_id):
                raise ForbiddenError("Лікар може переглядати лише власну аналітику завантаженості.")
            effective_doctor_id: str | None = str(doctor.id)
        elif user.role == UserRole.CLINIC_MANAGER:
            effective_doctor_id = doctor_id
        else:
            raise ForbiddenError(
                "Доступ до аналітики завантаженості обмежено ролями ClinicManager та Doctor."
            )

        cache_key = (
            f"cache:analytics:workload:{effective_doctor_id or 'all'}:"
            f"{start_date.isoformat()}:{end_date.isoformat()}:{page}:{limit}"
        )
        cached = cls._cache_get(cache_key)
        if cached is not None:
            return cached  # type: ignore[no-any-return]

        qs = WorkloadMetric.objects.select_related("doctor").filter(
            report_date__gte=start_date,
            report_date__lte=end_date,
        )
        if effective_doctor_id:
            qs = qs.filter(doctor_id=effective_doctor_id)

        total = qs.count()
        offset = (page - 1) * limit
        rows = list(qs[offset : offset + limit])

        payload = {
            "items": [
                {
                    "id": str(row.id),
                    "doctor_id": str(row.doctor_id),
                    "doctor_name": row.doctor.full_name,
                    "specialty": row.doctor.specialty,
                    "report_date": row.report_date.isoformat(),
                    "utilization_rate": float(row.utilization_rate),
                    "total_booked_minutes": row.total_booked_minutes,
                    "total_available_minutes": row.total_available_minutes,
                    "idle_minutes": row.idle_minutes,
                    "calculated_at": row.calculated_at.isoformat(),
                }
                for row in rows
            ],
            "total": total,
            "page": page,
            "limit": limit,
        }
        cls._cache_set(cache_key, payload)
        return payload

    @classmethod
    def get_heatmap(
        cls,
        user: User,
        start_date: date,
        end_date: date,
        department_id: str | None = None,
    ) -> dict[str, Any]:
        if user.role != UserRole.CLINIC_MANAGER:
            raise ForbiddenError("Теплові карти навантаження доступні лише для ClinicManager.")

        cache_key = (
            f"cache:analytics:heatmap:{department_id or 'all'}:"
            f"{start_date.isoformat()}:{end_date.isoformat()}"
        )
        cached = cls._cache_get(cache_key)
        if cached is not None:
            return cached  # type: ignore[no-any-return]

        qs = ScheduleSlot.objects.filter(
            start_time__date__gte=start_date,
            start_time__date__lte=end_date,
        ).exclude(status=SlotStatus.CANCELLED)

        if department_id:
            qs = qs.filter(doctor__department_id=department_id)

        buckets: dict[tuple[int, int], list[int]] = defaultdict(lambda: [0, 0])
        for slot in qs.only("start_time", "status"):
            weekday = slot.start_time.isoweekday()
            hour = slot.start_time.hour
            buckets[(weekday, hour)][1] += 1
            if slot.status == SlotStatus.BOOKED:
                buckets[(weekday, hour)][0] += 1

        cells = [
            {
                "weekday": weekday,
                "hour": hour,
                "booked_slots": counts[0],
                "total_slots": counts[1],
                "utilization_rate": round(counts[0] / counts[1], 4) if counts[1] > 0 else 0.0,
            }
            for (weekday, hour), counts in sorted(buckets.items())
        ]
        payload = {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "cells": cells,
        }
        cls._cache_set(cache_key, payload)
        return payload

    @classmethod
    def get_no_show_stats(
        cls,
        user: User,
        start_date: date,
        end_date: date,
    ) -> dict[str, Any]:
        if user.role != UserRole.CLINIC_MANAGER:
            raise ForbiddenError("Звіт неявок (No-Show) доступний лише для ClinicManager.")

        cache_key = f"cache:analytics:noshow:{start_date.isoformat()}:{end_date.isoformat()}"
        cached = cls._cache_get(cache_key)
        if cached is not None:
            return cached  # type: ignore[no-any-return]

        rows = (
            Appointment.objects.filter(
                slot__start_time__date__gte=start_date,
                slot__start_time__date__lte=end_date,
            )
            .values("slot__doctor__specialty")
            .annotate(
                total_appointments=Count("id"),
                no_show_count=Count("id", filter=Q(status=AppointmentStatus.NO_SHOW)),
                cancelled_count=Count("id", filter=Q(status=AppointmentStatus.CANCELLED)),
            )
            .order_by("slot__doctor__specialty")
        )

        items = []
        for row in rows:
            total = int(row["total_appointments"])
            no_show = int(row["no_show_count"])
            items.append(
                {
                    "specialty": row["slot__doctor__specialty"],
                    "total_appointments": total,
                    "no_show_count": no_show,
                    "cancelled_count": int(row["cancelled_count"]),
                    "no_show_rate": round(no_show / total, 4) if total > 0 else 0.0,
                }
            )

        payload = {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "items": items,
        }
        cls._cache_set(cache_key, payload)
        return payload
