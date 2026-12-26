"""Repository layer isolating transactional PostgreSQL operations (Unit of Work)."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

from django.db import DatabaseError, IntegrityError, transaction
from kombu.exceptions import OperationalError as KombuOperationalError

from apps.accounts.models import User
from apps.common.exceptions import ConflictError, DatabaseTransactionError, ResourceNotFoundError
from apps.scheduling.hold_manager import HoldSlotManager
from apps.scheduling.models import (
    Appointment,
    AppointmentStatus,
    AuditActionType,
    AuditLog,
    PendingWorkloadSync,
    ScheduleSlot,
    SlotStatus,
)

logger = logging.getLogger(__name__)


def _dispatch_after_commit(
    doctor_id: str,
    report_date: date,
    appointment_id: str,
    event: str,
) -> None:
    """Safely dispatch Celery tasks after COMMIT; record compensation on broker outage (EF-04A)."""
    from apps.analytics.tasks import recalc_workload, send_booking_notification

    try:
        recalc_workload.delay(doctor_id, report_date.isoformat())
        send_booking_notification.delay(appointment_id, event)
    except (KombuOperationalError, Exception):
        PendingWorkloadSync.objects.get_or_create(doctor_id=doctor_id, report_date=report_date)


class AppointmentRepository:
    @staticmethod
    def create_appointment_tx(
        slot_id: Any,
        patient_id: Any,
        visit_reason: str,
        performed_by: User,
        client_ip: str,
    ) -> Appointment:
        try:
            with transaction.atomic():
                try:
                    slot = (
                        ScheduleSlot.objects.select_for_update()
                        .select_related("doctor")
                        .get(id=slot_id)
                    )
                except ScheduleSlot.DoesNotExist as exc:
                    raise ResourceNotFoundError("Часовий слот не знайдено.") from exc

                if slot.status not in (SlotStatus.FREE, SlotStatus.ON_HOLD):
                    raise ConflictError(
                        "Слот вже зайнято або скасовано.",
                        error_code="CONFLICT_SLOT_BOOKED",
                    )

                appointment = Appointment.objects.create(
                    slot=slot,
                    patient_id=patient_id,
                    status=AppointmentStatus.SCHEDULED,
                    visit_reason=visit_reason,
                )
                slot.status = SlotStatus.BOOKED
                slot.hold_expires_at = None
                slot.save(update_fields=["status", "hold_expires_at", "updated_at"])

                AuditLog.objects.create(
                    appointment=appointment,
                    performed_by=performed_by,
                    action_type=AuditActionType.APPOINTMENT_CREATED,
                    old_status=None,
                    new_status=AppointmentStatus.SCHEDULED,
                    ip_address=client_ip,
                    details={"slot_id": str(slot.id), "doctor_id": str(slot.doctor_id)},
                )

                doctor_id = str(slot.doctor_id)
                report_date = slot.start_time.date()
                app_id = str(appointment.id)

                def _on_commit() -> None:
                    HoldSlotManager.release_hold(slot.id)
                    _dispatch_after_commit(doctor_id, report_date, app_id, "CREATED")

                transaction.on_commit(_on_commit)
                return appointment

        except (ConflictError, ResourceNotFoundError):
            raise
        except IntegrityError as exc:
            raise ConflictError(
                "Конфлікт унікальності бронювання слота.",
                error_code="CONFLICT_SLOT_BOOKED",
            ) from exc
        except DatabaseError as exc:
            # EF-03A compensation: preserve patient hold for 300s and log rollback
            HoldSlotManager.extend_hold(slot_id, extra_seconds=300)
            try:
                AuditLog.objects.create(
                    appointment=None,
                    performed_by=performed_by,
                    action_type=AuditActionType.DB_TIMEOUT_ROLLBACK,
                    ip_address=client_ip,
                    details={"slot_id": str(slot_id), "error": str(exc)},
                )
            except Exception as audit_exc:
                logger.warning("Failed to persist DB_TIMEOUT_ROLLBACK audit log: %s", audit_exc)
            raise DatabaseTransactionError(
                "Тимчасова помилка збереження запису. "
                "Ваш слот залишається зарезервованим, повторіть підтвердження."
            ) from exc
