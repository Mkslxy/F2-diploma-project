"""Strict DTO serializers for slots, bookings, optimization recommendations, and audit logs."""

from __future__ import annotations

import re
from typing import Any

from rest_framework import serializers

from apps.accounts.models import UserRole
from apps.common.crypto import decrypt_medical_notes
from apps.common.serializers import StrictDTOMixin
from apps.scheduling.models import Appointment, AuditLog, ScheduleSlot

CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f]")


class ScheduleSlotSerializer(serializers.ModelSerializer[ScheduleSlot]):
    doctor_id = serializers.UUIDField(read_only=True)
    doctor_name = serializers.CharField(source="doctor.full_name", read_only=True)
    specialty = serializers.CharField(source="doctor.specialty", read_only=True)
    room_number = serializers.CharField(source="doctor.room_number", read_only=True)

    class Meta:
        model = ScheduleSlot
        fields = [
            "id",
            "doctor_id",
            "doctor_name",
            "specialty",
            "room_number",
            "start_time",
            "end_time",
            "status",
            "hold_expires_at",
            "created_at",
        ]

    def to_representation(self, instance: ScheduleSlot) -> dict[str, Any]:
        data = super().to_representation(instance)
        active_holds: dict[str, Any] = self.context.get("active_holds", {})
        if instance.status == "FREE" and str(instance.id) in active_holds:
            data["status"] = "ON_HOLD"
            data["hold_expires_at"] = active_holds[str(instance.id)].isoformat()
        return data


class HoldSlotRequestSerializer(StrictDTOMixin, serializers.Serializer):
    patient_id = serializers.UUIDField()


class CreateAppointmentRequestSerializer(StrictDTOMixin, serializers.Serializer):
    slot_id = serializers.UUIDField()
    patient_id = serializers.UUIDField()
    visit_reason = serializers.CharField(min_length=5, max_length=500)

    def validate_visit_reason(self, value: str) -> str:
        if CONTROL_CHAR_RE.search(value):
            raise serializers.ValidationError(
                "Поле visit_reason містить недопустимі керуючі символи."
            )
        return value.strip()


class UpdateAppointmentStatusRequestSerializer(StrictDTOMixin, serializers.Serializer):
    new_status = serializers.ChoiceField(
        choices=["IN_PROGRESS", "COMPLETED", "CANCELLED", "NO_SHOW"]
    )
    medical_notes = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, allow_null=True
    )
    cancellation_reason = serializers.CharField(
        max_length=500, required=False, allow_blank=True, allow_null=True
    )


class RescheduleAppointmentRequestSerializer(StrictDTOMixin, serializers.Serializer):
    target_slot_id = serializers.UUIDField()
    reason = serializers.CharField(
        max_length=500, required=False, allow_blank=True, allow_null=True
    )


class AppointmentSerializer(serializers.ModelSerializer[Appointment]):
    slot_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)
    doctor_id = serializers.UUIDField(source="slot.doctor_id", read_only=True)
    medical_notes = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            "id",
            "slot_id",
            "patient_id",
            "doctor_id",
            "status",
            "visit_reason",
            "medical_notes",
            "cancellation_reason",
            "created_at",
            "updated_at",
        ]

    def get_medical_notes(self, obj: Appointment) -> str | None:
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user and getattr(user, "role", None) in (UserRole.DOCTOR, UserRole.CLINIC_MANAGER):
            return decrypt_medical_notes(obj.medical_notes)
        return None


class AuditLogSerializer(serializers.ModelSerializer[AuditLog]):
    appointment_id = serializers.UUIDField(read_only=True, allow_null=True)
    performed_by = serializers.UUIDField(source="performed_by_id", read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "appointment_id",
            "performed_by",
            "action_type",
            "old_status",
            "new_status",
            "ip_address",
            "details",
            "created_at",
        ]
