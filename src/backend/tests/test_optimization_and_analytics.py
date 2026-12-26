"""Tests for heuristic workload optimization (FR-OPT), Algorithm 3, heatmaps, and No-Show."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from unittest.mock import patch

from celery.exceptions import Retry
from django.core import mail
from django.db import DatabaseError

from apps.analytics.models import WorkloadMetric
from apps.analytics.tasks import (
    compute_doctor_day_metrics,
    recalc_workload,
    send_upcoming_reminders,
)
from apps.scheduling.models import Appointment, AppointmentStatus, ScheduleSlot, SlotStatus


def test_heuristic_optimizer_balances_load_and_prefers_adjacent_slots(
    auth_client: Any,
    clinic_users: dict[str, Any],
) -> None:
    doc1 = clinic_users["doctor_1"]
    doc2 = clinic_users["doctor_2"]
    slot_day = clinic_users["slot_1"].start_time.date()
    base = datetime.combine(slot_day, datetime.min.time(), tzinfo=UTC) + timedelta(hours=11)

    ScheduleSlot.objects.filter(doctor=doc1).update(status=SlotStatus.BOOKED)
    ScheduleSlot.objects.create(
        doctor=doc1, start_time=base, end_time=base + timedelta(minutes=30), status=SlotStatus.FREE
    )

    ScheduleSlot.objects.create(
        doctor=doc2, start_time=base, end_time=base + timedelta(minutes=30), status=SlotStatus.FREE
    )
    ScheduleSlot.objects.create(
        doctor=doc2,
        start_time=base + timedelta(minutes=35),
        end_time=base + timedelta(minutes=65),
        status=SlotStatus.BOOKED,
    )
    ScheduleSlot.objects.create(
        doctor=doc2,
        start_time=base + timedelta(hours=4),
        end_time=base + timedelta(hours=4, minutes=30),
        status=SlotStatus.FREE,
    )

    client = auth_client(clinic_users["pat_user_1"])
    res = client.get(
        f"/api/v1/schedule/recommendations?specialty=Кардіолог&start_date={slot_day}&end_date={slot_day}&limit=5"
    )
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) >= 3
    assert items[0]["slot"]["doctor_id"] == str(doc2.id)
    assert items[0]["fills_adjacent_gap"] is True
    assert items[0]["doctor_utilization_rate"] < 0.5


def test_algorithm_3_zero_division_guard_and_retry_backoff(
    clinic_users: dict[str, Any],
    fake_redis: Any,
) -> None:
    _, cache_redis = fake_redis
    doc2 = clinic_users["doctor_2"]
    day = clinic_users["slot_1"].start_time.date()
    empty_day = day + timedelta(days=30)

    metrics = compute_doctor_day_metrics(str(doc2.id), empty_day)
    assert metrics["utilization_rate"] == Decimal("0.0000")
    assert metrics["idle_minutes"] == 0

    res = recalc_workload(str(doc2.id), day.isoformat())
    assert "utilization_rate" in res
    assert cache_redis.get(f"cache:workload:{doc2.id}:{day.isoformat()}") is not None

    with (
        patch(
            "apps.analytics.tasks.WorkloadMetric.objects.update_or_create",
            side_effect=DatabaseError("lock"),
        ),
        patch.object(recalc_workload, "retry", side_effect=Retry()) as mock_retry,
    ):
        try:
            recalc_workload(str(doc2.id), empty_day.isoformat())
        except Retry:
            pass
        mock_retry.assert_called_once()
        assert mock_retry.call_args.kwargs["countdown"] == 10


def test_analytics_rbac_cache_heatmap_noshow_and_reminders(
    auth_client: Any,
    clinic_users: dict[str, Any],
) -> None:
    doc1 = clinic_users["doctor_1"]
    slot1 = clinic_users["slot_1"]
    slot2 = clinic_users["slot_2"]
    day = slot1.start_time.date()

    slot1.status = SlotStatus.BOOKED
    slot1.save()
    slot2.status = SlotStatus.BOOKED
    slot2.save()
    Appointment.objects.create(
        slot=slot1,
        patient=clinic_users["patient_1"],
        status=AppointmentStatus.NO_SHOW,
        visit_reason="Консультація",
    )
    app2 = Appointment.objects.create(
        slot=slot2,
        patient=clinic_users["patient_2"],
        status=AppointmentStatus.SCHEDULED,
        visit_reason="Повторний прийом",
    )
    target_time = datetime.now(UTC) + timedelta(hours=24)
    slot2.start_time = target_time
    slot2.end_time = target_time + timedelta(minutes=30)
    slot2.save()

    recalc_workload(str(doc1.id), day.isoformat())
    assert WorkloadMetric.objects.filter(doctor=doc1, report_date=day).exists()

    pat_client = auth_client(clinic_users["pat_user_1"])
    assert (
        pat_client.get(f"/api/v1/analytics/workload?start_date={day}&end_date={day}").status_code
        == 403
    )

    doc_client = auth_client(clinic_users["doc_user_1"])
    assert (
        doc_client.get(
            f"/api/v1/analytics/workload?doctor_id={clinic_users['doctor_2'].id}"
            f"&start_date={day}&end_date={day}"
        ).status_code
        == 403
    )
    assert (
        doc_client.get(
            f"/api/v1/analytics/workload?start_date={day}&end_date={day}"
        ).status_code
        == 200
    )

    mgr_client = auth_client(clinic_users["manager"])
    end_day = max(day, target_time.date())
    wl_res = mgr_client.get(f"/api/v1/analytics/workload?start_date={day}&end_date={end_day}")
    assert wl_res.status_code == 200
    assert wl_res.json()["total"] >= 1
    # Second request hits Redis cache cleanly
    cached_res = mgr_client.get(f"/api/v1/analytics/workload?start_date={day}&end_date={end_day}")
    assert cached_res.status_code == 200

    hm_res = mgr_client.get(f"/api/v1/analytics/heatmap?start_date={day}&end_date={end_day}")
    assert hm_res.status_code == 200
    assert len(hm_res.json()["cells"]) >= 1

    ns_res = mgr_client.get(f"/api/v1/analytics/no-show?start_date={day}&end_date={end_day}")
    assert ns_res.status_code == 200
    assert ns_res.json()["items"][0]["no_show_count"] == 1
    assert ns_res.json()["items"][0]["no_show_rate"] == 0.5

    rem1 = send_upcoming_reminders()
    assert rem1["sent_24h"] == 1
    rem2 = send_upcoming_reminders()
    assert rem2["sent_24h"] == 0
    app2.refresh_from_db()
    assert app2.reminded_24h is True
    assert len(mail.outbox) >= 1
