"""Core domain service orchestrating holds, appointments, FSM updates, and rescheduling."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from django.db import transaction

from apps.accounts.models import User, UserRole
from apps.clinic.models import Patient
from apps.common.crypto import encrypt_medical_notes
from apps.common.exceptions import ConflictError, ForbiddenError, ResourceNotFoundError
from apps.scheduling.fsm import AppointmentStateMachine
from apps.scheduling.hold_manager import HoldSlotManager
from apps.scheduling.models import (
    Appointment,
    AppointmentStatus,
    AuditActionType,
    AuditLog,
    ScheduleSlot,
    SlotStatus,
)
from apps.scheduling.repositories import AppointmentRepository, _dispatch_after_commit


class AppointmentService:
    @staticmethod
    def _assert_patient_actor_access(user: User, patient_id: Any) -> Patient:
        try:
            patient = Patient.objects.get(id=patient_id)
        except Patient.DoesNotExist as exc:
            raise ResourceNotFoundError("Профіль пацієнта не знайдено.") from exc

        if user.role == UserRole.PATIENT:
            user_patient = getattr(user, "patient_profile", None)
            if not user_patient or str(user_patient.id) != str(patient.id):
                raise ForbiddenError(
                    "Пацієнт може бронювати лише для власного профілю (IDOR Guard)."
                )
        elif user.role not in (UserRole.REGISTRAR, UserRole.CLINIC_MANAGER):
            raise ForbiddenError(
                "Бронювання дозволено лише пацієнту, реєстратору або керівнику."
            )
        return patient

    @classmethod
    def hold_slot(cls, user: User, slot_id: Any, patient_id: Any) -> tuple[datetime, int]:
        cls._assert_patient_actor_access(user, patient_id)
        try:
            slot = ScheduleSlot.objects.get(id=slot_id)
        except ScheduleSlot.DoesNotExist as exc:
            raise ResourceNotFoundError("Часовий слот не знайдено.") from exc

        if slot.status != SlotStatus.FREE:
            raise ConflictError(
                "Слот недоступний для тимчасового резервування.",
                error_code="CONFLICT_SLOT_HELD",
            )
        return HoldSlotManager.acquire_hold(slot.id, patient_id)

    @classmethod
    def create_appointment(
        cls,
        user: User,
        slot_id: Any,
        patient_id: Any,
        visit_reason: str,
        client_ip: str,
    ) -> Appointment:
        patient = cls._assert_patient_actor_access(user, patient_id)
        HoldSlotManager.verify_hold(slot_id, patient.id)
        return AppointmentRepository.create_appointment_tx(
            slot_id=slot_id,
            patient_id=patient.id,
            visit_reason=visit_reason,
            performed_by=user,
            client_ip=client_ip,
        )

    @staticmethod
    def list_appointments_for_user(
        user: User,
        status_filter: str | None = None,
        doctor_id_filter: str | None = None,
    ) -> Any:
        qs = Appointment.objects.select_related("slot", "slot__doctor", "patient")
        if user.role == UserRole.PATIENT:
            patient = getattr(user, "patient_profile", None)
            qs = qs.filter(patient=patient) if patient else qs.none()
        elif user.role == UserRole.DOCTOR:
            doctor = getattr(user, "doctor_profile", None)
            qs = qs.filter(slot__doctor=doctor) if doctor else qs.none()
        elif user.role not in (UserRole.REGISTRAR, UserRole.CLINIC_MANAGER):
            qs = qs.none()

        if status_filter:
            qs = qs.filter(status=status_filter)
        if doctor_id_filter and user.role in (UserRole.REGISTRAR, UserRole.CLINIC_MANAGER):
            qs = qs.filter(slot__doctor_id=doctor_id_filter)
        return qs

    @staticmethod
    @transaction.atomic
    def update_status(
        user: User,
        appointment_id: Any,
        new_status: str,
        client_ip: str,
        medical_notes: str | None = None,
        cancellation_reason: str | None = None,
    ) -> Appointment:
        try:
            appointment = (
                Appointment.objects.select_for_update()
                .select_related("slot", "slot__doctor", "patient")
                .get(id=appointment_id)
            )
        except Appointment.DoesNotExist as exc:
            raise ResourceNotFoundError("Запис на прийом не знайдено.") from exc

        # IDOR & RBAC ownership verification
        if user.role == UserRole.DOCTOR:
            if appointment.slot.doctor.user_id != user.id:
                raise ForbiddenError("Лікар може змінювати статуси лише власних прийомів.")
        elif user.role == UserRole.PATIENT:
            user_patient = getattr(user, "patient_profile", None)
            if not user_patient or appointment.patient_id != user_patient.id:
                raise ForbiddenError("Пацієнт може керувати лише власними записами.")
            if new_status != AppointmentStatus.CANCELLED:
                raise ForbiddenError("Пацієнт може лише скасувати власний прийом.")
        elif user.role not in (UserRole.REGISTRAR, UserRole.CLINIC_MANAGER):
            raise ForbiddenError("Недостатньо прав для зміни статусу прийому.")

        AppointmentStateMachine.validate_transition(appointment.status, new_status)

        if medical_notes is not None and user.role not in (
            UserRole.DOCTOR,
            UserRole.CLINIC_MANAGER,
        ):
            raise ForbiddenError("Клінічні нотатки може вносити лише лікар.")

        old_status = appointment.status
        appointment.status = new_status
        update_fields = ["status", "updated_at"]

        if medical_notes is not None:
            appointment.medical_notes = encrypt_medical_notes(medical_notes)
            update_fields.append("medical_notes")
        if cancellation_reason is not None:
            appointment.cancellation_reason = cancellation_reason
            update_fields.append("cancellation_reason")

        appointment.save(update_fields=update_fields)

        if new_status == AppointmentStatus.CANCELLED:
            slot = ScheduleSlot.objects.select_for_update().get(id=appointment.slot_id)
            slot.status = SlotStatus.FREE
            slot.hold_expires_at = None
            slot.save(update_fields=["status", "hold_expires_at", "updated_at"])

        AuditLog.objects.create(
            appointment=appointment,
            performed_by=user,
            action_type=AuditActionType.STATUS_CHANGED,
            old_status=old_status,
            new_status=new_status,
            ip_address=client_ip,
            details={"doctor_id": str(appointment.slot.doctor_id)},
        )

        doctor_id = str(appointment.slot.doctor_id)
        report_date = appointment.slot.start_time.date()
        app_id = str(appointment.id)
        event = "CANCELLED" if new_status == AppointmentStatus.CANCELLED else "UPDATED"

        transaction.on_commit(lambda: _dispatch_after_commit(doctor_id, report_date, app_id, event))
        return appointment

    @staticmethod
    @transaction.atomic
    def reschedule(
        user: User,
        appointment_id: Any,
        target_slot_id: Any,
        client_ip: str,
        reason: str | None = None,
    ) -> Appointment:
        try:
            current_app = (
                Appointment.objects.select_for_update()
                .select_related("slot", "slot__doctor", "patient")
                .get(id=appointment_id)
            )
        except Appointment.DoesNotExist as exc:
            raise ResourceNotFoundError("Запис на прийом не знайдено.") from exc

        if user.role == UserRole.PATIENT:
            user_patient = getattr(user, "patient_profile", None)
            if not user_patient or current_app.patient_id != user_patient.id:
                raise ForbiddenError("Пацієнт може переносити лише власні записи.")
        elif user.role not in (UserRole.REGISTRAR, UserRole.CLINIC_MANAGER):
            raise ForbiddenError("Перенесення прийому недоступне для цієї ролі.")

        if current_app.status != AppointmentStatus.SCHEDULED:
            raise ConflictError(
                "Перенести можна лише прийом у статусі «Заплановано».",
                error_code="INVALID_FSM_TRANSITION",
            )
        if str(current_app.slot_id) == str(target_slot_id):
            raise ConflictError(
                "Цільовий слот збігається з поточним.", error_code="CONFLICT_SAME_SLOT"
            )

        # Lock slots in deterministic UUID order to eliminate deadlocks
        slot_ids_sorted = sorted([current_app.slot_id, target_slot_id], key=str)
        locked_slots = {
            str(s.id): s
            for s in ScheduleSlot.objects.select_for_update()
            .select_related("doctor")
            .filter(id__in=slot_ids_sorted)
        }
        old_slot = locked_slots.get(str(current_app.slot_id))
        target_slot = locked_slots.get(str(target_slot_id))
        if not target_slot or not old_slot:
            raise ResourceNotFoundError("Цільовий слот не знайдено.")

        if target_slot.status != SlotStatus.FREE:
            raise ConflictError("Цільовий слот вже зайнятий.", error_code="CONFLICT_SLOT_BOOKED")

        # If target slot has an active hold, verify current patient owns it
        active_holds = HoldSlotManager.get_active_holds([target_slot.id])
        if str(target_slot.id) in active_holds:
            HoldSlotManager.verify_hold(target_slot.id, current_app.patient_id)

        old_app_status = current_app.status
        current_app.status = AppointmentStatus.CANCELLED
        current_app.cancellation_reason = reason or f"Перенесено на слот {target_slot.id}"
        current_app.save(update_fields=["status", "cancellation_reason", "updated_at"])

        old_slot.status = SlotStatus.FREE
        old_slot.hold_expires_at = None
        old_slot.save(update_fields=["status", "hold_expires_at", "updated_at"])

        new_app = Appointment.objects.create(
            slot=target_slot,
            patient=current_app.patient,
            status=AppointmentStatus.SCHEDULED,
            visit_reason=current_app.visit_reason,
        )
        target_slot.status = SlotStatus.BOOKED
        target_slot.hold_expires_at = None
        target_slot.save(update_fields=["status", "hold_expires_at", "updated_at"])

        AuditLog.objects.create(
            appointment=new_app,
            performed_by=user,
            action_type=AuditActionType.APPOINTMENT_RESCHEDULED,
            old_status=old_app_status,
            new_status=AppointmentStatus.SCHEDULED,
            ip_address=client_ip,
            details={
                "previous_appointment_id": str(current_app.id),
                "old_slot_id": str(old_slot.id),
                "target_slot_id": str(target_slot.id),
            },
        )

        old_doc = str(old_slot.doctor_id)
        old_date = old_slot.start_time.date()
        new_doc = str(target_slot.doctor_id)
        new_date = target_slot.start_time.date()
        new_app_id = str(new_app.id)

        def _on_commit() -> None:
            HoldSlotManager.release_hold(target_slot.id)
            _dispatch_after_commit(old_doc, old_date, new_app_id, "RESCHEDULED")
            if (old_doc, old_date) != (new_doc, new_date):
                _dispatch_after_commit(new_doc, new_date, new_app_id, "RESCHEDULED")

        transaction.on_commit(_on_commit)
        return new_app
