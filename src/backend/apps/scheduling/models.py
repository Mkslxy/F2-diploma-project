"""Scheduling models: SCHEDULE_SLOTS, APPOINTMENTS (3NF), AUDIT_LOGS (Append-Only)."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.clinic.models import Doctor, Patient


class SlotStatus(models.TextChoices):
    FREE = "FREE", "Вільний"
    ON_HOLD = "ON_HOLD", "Утримується"
    BOOKED = "BOOKED", "Заброньований"
    CANCELLED = "CANCELLED", "Скасований"


class AppointmentStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED", "Заплановано"
    IN_PROGRESS = "IN_PROGRESS", "Триває прийом"
    COMPLETED = "COMPLETED", "Завершено"
    CANCELLED = "CANCELLED", "Скасовано"
    NO_SHOW = "NO_SHOW", "Неявка"


class AuditActionType(models.TextChoices):
    APPOINTMENT_CREATED = "APPOINTMENT_CREATED", "Створення запису"
    STATUS_CHANGED = "STATUS_CHANGED", "Зміна статусу"
    APPOINTMENT_RESCHEDULED = "APPOINTMENT_RESCHEDULED", "Перенесення запису"
    DB_TIMEOUT_ROLLBACK = "DB_TIMEOUT_ROLLBACK", "Відкат при збої БД"
    SYSTEM_CHECK = "SYSTEM_CHECK", "Системна перевірка"


class ScheduleSlot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE,
        related_name="schedule_slots",
    )
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=SlotStatus.choices,
        default=SlotStatus.FREE,
    )
    hold_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "schedule_slots"
        ordering = ["start_time"]
        indexes = [
            models.Index(fields=["doctor", "start_time", "status"], name="idx_slots_doctor_range"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="chk_slot_end_after_start",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.doctor.full_name} [{self.start_time:%Y-%m-%d %H:%M}] ({self.status})"


class Appointment(models.Model):
    """Appointment entity in strict 3NF (doctor_id derived via slot -> doctor JOIN)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slot = models.ForeignKey(
        ScheduleSlot,
        on_delete=models.RESTRICT,
        related_name="appointments",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.RESTRICT,
        related_name="appointments",
    )
    status = models.CharField(
        max_length=20,
        choices=AppointmentStatus.choices,
        default=AppointmentStatus.SCHEDULED,
    )
    visit_reason = models.CharField(max_length=500)
    medical_notes = models.TextField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=500, null=True, blank=True)
    reminded_24h = models.BooleanField(default=False)
    reminded_2h = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "appointments"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["slot"],
                condition=~Q(status=AppointmentStatus.CANCELLED),
                name="idx_appointments_slot_unique",
            ),
        ]

    def __str__(self) -> str:
        return f"Appointment {self.id} ({self.status})"


class AuditLog(models.Model):
    """Append-Only security audit log; updates and deletions are forbidden."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.RESTRICT,
        related_name="audit_logs",
    )
    action_type = models.CharField(
        max_length=50,
        choices=AuditActionType.choices,
        db_index=True,
    )
    old_status = models.CharField(max_length=20, null=True, blank=True)
    new_status = models.CharField(max_length=20, null=True, blank=True)
    ip_address = models.GenericIPAddressField()
    details = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-created_at"]

    def save(self, *args: object, **kwargs: object) -> None:
        if not self._state.adding:
            raise PermissionError("Журнал AUDIT_LOGS є незмінним (append-only): UPDATE заборонено.")
        super().save(*args, **kwargs)  # type: ignore[arg-type]

    def delete(self, *args: object, **kwargs: object) -> tuple[int, dict[str, int]]:
        raise PermissionError("Журнал AUDIT_LOGS є незмінним (append-only): DELETE заборонено.")


class PendingWorkloadSync(models.Model):
    """Compensation queue when Redis broker is unreachable during transaction.on_commit."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    doctor_id = models.UUIDField()
    report_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pending_workload_sync"
        unique_together = [("doctor_id", "report_date")]
