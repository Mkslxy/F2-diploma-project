"""Celery async tasks for Algorithm 3 workload aggregation, notifications, and reminders."""

from __future__ import annotations

import http.client
import json
import logging
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db import DatabaseError
from redis.exceptions import RedisError

from apps.analytics.models import WorkloadMetric
from apps.common.redis_client import get_cache_redis
from apps.scheduling.models import (
    Appointment,
    AppointmentStatus,
    PendingWorkloadSync,
    ScheduleSlot,
    SlotStatus,
)

logger = logging.getLogger(__name__)


def _invalidate_analytics_cache() -> None:
    try:
        cache = get_cache_redis()
        for key in cache.scan_iter("cache:analytics:*"):
            cache.delete(key)
    except RedisError:
        pass


def compute_doctor_day_metrics(doctor_id: str, target_date: date) -> dict[str, Any]:
    """Algorithm 3 implementation with explicit N=0 / TotalMinutes=0 zero-division guard."""
    slots = list(
        ScheduleSlot.objects.filter(doctor_id=doctor_id, start_time__date=target_date).only(
            "start_time", "end_time", "status"
        )
    )
    total_minutes = 0
    booked_minutes = 0
    n = len(slots)

    for slot in slots:
        duration = int((slot.end_time - slot.start_time).total_seconds() // 60)
        if duration <= 0:
            continue
        if slot.status != SlotStatus.CANCELLED:
            total_minutes += duration
        if slot.status == SlotStatus.BOOKED:
            booked_minutes += duration

    if n == 0 or total_minutes == 0:
        utilization = Decimal("0.0000")
        idle_minutes = 0
    else:
        utilization = (Decimal(booked_minutes) / Decimal(total_minutes)).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        idle_minutes = max(0, total_minutes - booked_minutes)

    return {
        "utilization_rate": utilization,
        "total_booked_minutes": booked_minutes,
        "total_available_minutes": total_minutes,
        "idle_minutes": idle_minutes,
    }


@shared_task(bind=True, max_retries=3)
def recalc_workload(self: Any, doctor_id: str, target_date_str: str) -> dict[str, Any]:
    """Recalculate utilization rate for (DoctorID, TargetDate) with Exponential Backoff Retry."""
    target_date = date.fromisoformat(target_date_str)
    metrics = compute_doctor_day_metrics(doctor_id, target_date)

    try:
        obj, _ = WorkloadMetric.objects.update_or_create(
            doctor_id=doctor_id,
            report_date=target_date,
            defaults=metrics,
        )
    except DatabaseError as exc:
        retry_count = int(getattr(self.request, "retries", 0))
        if retry_count < self.max_retries:
            backoff = (2 ** (retry_count + 1)) * 5
            raise self.retry(exc=exc, countdown=backoff) from exc
        logger.error(
            "DLQ: failed recalc_workload for doctor=%s date=%s after retries: %s",
            doctor_id,
            target_date_str,
            exc,
        )
        raise

    cache_ttl = int(getattr(settings, "ANALYTICS_CACHE_TTL_SECONDS", 1800))
    try:
        cache = get_cache_redis()
        cache.set(
            f"cache:workload:{doctor_id}:{target_date_str}",
            str(obj.utilization_rate),
            ex=cache_ttl,
        )
        _invalidate_analytics_cache()
    except RedisError:
        pass

    return {
        "doctor_id": doctor_id,
        "report_date": target_date_str,
        "utilization_rate": float(obj.utilization_rate),
    }


def _send_telegram_message(text: str) -> None:
    token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
    chat_id = getattr(settings, "TELEGRAM_DEFAULT_CHAT_ID", "")
    if not token or not chat_id:
        return
    body = json.dumps({"chat_id": chat_id, "text": text})
    conn = http.client.HTTPSConnection("api.telegram.org", timeout=5)
    try:
        conn.request(
            "POST",
            f"/bot{token}/sendMessage",
            body=body,
            headers={"Content-Type": "application/json"},
        )
        conn.getresponse().read()
    finally:
        conn.close()


@shared_task(bind=True, max_retries=3)
def send_booking_notification(self: Any, appointment_id: str, event: str) -> bool:
    """Send Email/Telegram confirmation or reminder notification (FR-NOT-01)."""
    try:
        app = Appointment.objects.select_related("patient", "slot", "slot__doctor").get(
            id=appointment_id
        )
    except Appointment.DoesNotExist:
        return False

    recipient = app.patient.email
    doctor = app.slot.doctor
    when_str = app.slot.start_time.strftime("%Y-%m-%d %H:%M UTC")
    subject = f"[MedCenter] Статус візиту: {event}"
    body = (
        f"Пацієнт: {app.patient.full_name}\n"
        f"Лікар: {doctor.full_name} ({doctor.specialty})\n"
        f"Кабінет: {doctor.room_number}\n"
        f"Час прийому: {when_str}\n"
        f"Статус: {app.status}"
    )

    try:
        if recipient:
            send_mail(
                subject=subject,
                message=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient],
                fail_silently=False,
            )
        _send_telegram_message(f"{subject}\n{body}")
    except Exception as exc:
        retry_count = int(getattr(self.request, "retries", 0))
        if retry_count < self.max_retries:
            backoff = (2 ** (retry_count + 1)) * 5
            raise self.retry(exc=exc, countdown=backoff) from exc
        logger.error("DLQ: failed notification for appointment=%s: %s", appointment_id, exc)
        return False

    return True


@shared_task
def send_upcoming_reminders() -> dict[str, int]:
    """Two-tier Celery Beat reminders: 24h and 2h before scheduled appointments (FR-NOT-02)."""
    now = datetime.now(UTC)
    sent_24h = 0
    sent_2h = 0

    window_24h = Appointment.objects.filter(
        status=AppointmentStatus.SCHEDULED,
        reminded_24h=False,
        slot__start_time__gte=now + timedelta(hours=23),
        slot__start_time__lte=now + timedelta(hours=25),
    )
    for app in window_24h:
        send_booking_notification.delay(str(app.id), "REMINDER_24H")
        app.reminded_24h = True
        app.save(update_fields=["reminded_24h", "updated_at"])
        sent_24h += 1

    window_2h = Appointment.objects.filter(
        status=AppointmentStatus.SCHEDULED,
        reminded_2h=False,
        slot__start_time__gte=now + timedelta(minutes=90),
        slot__start_time__lte=now + timedelta(minutes=150),
    )
    for app in window_2h:
        send_booking_notification.delay(str(app.id), "REMINDER_2H")
        app.reminded_2h = True
        app.save(update_fields=["reminded_2h", "updated_at"])
        sent_2h += 1

    return {"sent_24h": sent_24h, "sent_2h": sent_2h}


@shared_task
def reconcile_missed_workload() -> int:
    """Drain compensation records created during transient Redis broker outages (EF-04A)."""
    pending = list(PendingWorkloadSync.objects.all()[:100])
    processed = 0
    for item in pending:
        recalc_workload.delay(str(item.doctor_id), item.report_date.isoformat())
        item.delete()
        processed += 1
    return processed
