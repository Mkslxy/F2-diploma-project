"""Heuristic slot recommendation & workload balancing engine (FR-OPT-01, FR-OPT-02)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

from django.db.models import QuerySet

from apps.analytics.models import WorkloadMetric
from apps.scheduling.hold_manager import HoldSlotManager
from apps.scheduling.models import ScheduleSlot, SlotStatus


class HeuristicSlotOptimizer:
    """Rank available slots by doctor load balance and adjacent gap elimination."""

    BALANCE_WEIGHT = 0.6
    ADJACENCY_WEIGHT = 0.4
    MAX_GAP_MINUTES = 15

    @classmethod
    def recommend_slots(
        cls,
        start_date: date,
        end_date: date,
        specialty: str | None = None,
        doctor_id: Any = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        base_qs: QuerySet[ScheduleSlot] = ScheduleSlot.objects.select_related("doctor").filter(
            start_time__date__gte=start_date,
            start_time__date__lte=end_date,
            doctor__is_active=True,
        )
        if doctor_id:
            base_qs = base_qs.filter(doctor_id=doctor_id)
        if specialty:
            base_qs = base_qs.filter(doctor__specialty__iexact=specialty.strip())

        all_slots = list(base_qs.order_by("start_time"))
        if not all_slots:
            return []

        free_slots = [s for s in all_slots if s.status == SlotStatus.FREE]
        active_holds = HoldSlotManager.get_active_holds([s.id for s in free_slots])
        available_slots = [s for s in free_slots if str(s.id) not in active_holds]
        if not available_slots:
            return []

        # Group all doctor-day slots to compute exact booked neighbors and fallback utilization
        day_slots_by_key: dict[tuple[str, date], list[ScheduleSlot]] = defaultdict(list)
        for slot in all_slots:
            day_slots_by_key[(str(slot.doctor_id), slot.start_time.date())].append(slot)

        doctor_ids = {s.doctor_id for s in available_slots}
        metrics_qs = WorkloadMetric.objects.filter(
            doctor_id__in=doctor_ids,
            report_date__gte=start_date,
            report_date__lte=end_date,
        )
        cached_util: dict[tuple[str, date], float] = {
            (str(m.doctor_id), m.report_date): float(m.utilization_rate) for m in metrics_qs
        }

        scored: list[dict[str, Any]] = []
        for slot in available_slots:
            key = (str(slot.doctor_id), slot.start_time.date())
            day_slots = day_slots_by_key[key]
            util_rate = cls._resolve_utilization(key, day_slots, cached_util)
            adj_score, fills_gap = cls._adjacency_score(slot, day_slots)

            balance_component = 1.0 - util_rate
            total_score = round(
                cls.BALANCE_WEIGHT * balance_component + cls.ADJACENCY_WEIGHT * adj_score,
                4,
            )

            reason_parts = [f"Завантаженість лікаря {round(util_rate * 100, 1)}%"]
            if fills_gap:
                reason_parts.append("прилягає до зайнятого слота (усуває простій)")
            elif adj_score < 0:
                reason_parts.append("створює невелике вікно очікування")

            scored.append(
                {
                    "slot": slot,
                    "score": total_score,
                    "doctor_utilization_rate": round(util_rate, 4),
                    "fills_adjacent_gap": fills_gap,
                    "reason": "; ".join(reason_parts),
                }
            )

        scored.sort(key=lambda item: (-item["score"], item["slot"].start_time))
        return scored[:limit]

    @staticmethod
    def _resolve_utilization(
        key: tuple[str, date],
        day_slots: list[ScheduleSlot],
        cached_util: dict[tuple[str, date], float],
    ) -> float:
        if key in cached_util:
            return cached_util[key]

        total_minutes = 0.0
        booked_minutes = 0.0
        for s in day_slots:
            if s.status == SlotStatus.CANCELLED:
                continue
            dur = (s.end_time - s.start_time).total_seconds() / 60.0
            if dur <= 0:
                continue
            total_minutes += dur
            if s.status == SlotStatus.BOOKED:
                booked_minutes += dur

        if total_minutes <= 0:
            return 0.0
        return round(booked_minutes / total_minutes, 4)

    @classmethod
    def _adjacency_score(
        cls,
        candidate: ScheduleSlot,
        day_slots: list[ScheduleSlot],
    ) -> tuple[float, bool]:
        booked = [s for s in day_slots if s.status == SlotStatus.BOOKED]
        if not booked:
            return 0.2, False

        buffer_allowance = max(cls.MAX_GAP_MINUTES, candidate.doctor.buffer_minutes + 5)
        left_adjacent = False
        right_adjacent = False
        creates_small_gap = False

        for b in booked:
            gap_before = (candidate.start_time - b.end_time).total_seconds() / 60.0
            gap_after = (b.start_time - candidate.end_time).total_seconds() / 60.0

            if 0 <= gap_before <= buffer_allowance:
                left_adjacent = True
            elif buffer_allowance < gap_before <= 45:
                creates_small_gap = True

            if 0 <= gap_after <= buffer_allowance:
                right_adjacent = True
            elif buffer_allowance < gap_after <= 45:
                creates_small_gap = True

        if left_adjacent and right_adjacent:
            return 1.0, True
        if left_adjacent or right_adjacent:
            return 0.7, True
        if creates_small_gap:
            return -0.2, False
        return 0.2, False
