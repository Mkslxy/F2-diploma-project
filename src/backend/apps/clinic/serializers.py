"""Strict DTO serializers for departments, rooms, doctors, and slot generation."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.clinic.models import Department, Doctor, Patient, Room
from apps.common.serializers import StrictDTOMixin


class DepartmentSerializer(serializers.ModelSerializer[Department]):
    class Meta:
        model = Department
        fields = ["id", "name", "description", "is_active"]
        read_only_fields = ["id", "is_active"]


class CreateDepartmentSerializer(StrictDTOMixin, serializers.Serializer):
    name = serializers.CharField(min_length=2, max_length=120)
    description = serializers.CharField(
        max_length=500, required=False, default="", allow_blank=True
    )


class RoomSerializer(serializers.ModelSerializer[Room]):
    department_id = serializers.UUIDField(read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = Room
        fields = ["id", "room_number", "department_id", "department_name", "floor", "is_active"]
        read_only_fields = ["id", "department_id", "department_name", "is_active"]


class PatientSerializer(serializers.ModelSerializer[Patient]):
    class Meta:
        model = Patient
        fields = ["id", "full_name", "phone", "email"]
        read_only_fields = ["id", "full_name", "phone", "email"]


class CreateRoomSerializer(StrictDTOMixin, serializers.Serializer):
    room_number = serializers.CharField(min_length=1, max_length=20)
    department_id = serializers.UUIDField()
    floor = serializers.IntegerField(min_value=-2, max_value=50, default=1)


class DoctorSerializer(serializers.ModelSerializer[Doctor]):
    user_id = serializers.UUIDField(read_only=True)
    department_id = serializers.UUIDField(read_only=True, allow_null=True)
    room_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = Doctor
        fields = [
            "id",
            "user_id",
            "department_id",
            "room_id",
            "full_name",
            "specialty",
            "room_number",
            "default_slot_minutes",
            "buffer_minutes",
            "is_active",
        ]


class CreateDoctorSerializer(StrictDTOMixin, serializers.Serializer):
    email = serializers.EmailField(max_length=255)
    password = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)
    full_name = serializers.CharField(min_length=3, max_length=150)
    specialty = serializers.CharField(min_length=2, max_length=100)
    room_number = serializers.CharField(min_length=1, max_length=20)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    room_id = serializers.UUIDField(required=False, allow_null=True)
    default_slot_minutes = serializers.ChoiceField(choices=[15, 30, 45, 60], default=30)
    buffer_minutes = serializers.IntegerField(min_value=0, max_value=15, default=5)


class GenerateSlotsRequestSerializer(StrictDTOMixin, serializers.Serializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    work_start_hour = serializers.IntegerField(min_value=6, max_value=20)
    work_end_hour = serializers.IntegerField(min_value=7, max_value=22)
    break_start_hour = serializers.IntegerField(
        min_value=6, max_value=21, required=False, allow_null=True
    )
    break_end_hour = serializers.IntegerField(
        min_value=7, max_value=22, required=False, allow_null=True
    )
    slot_minutes = serializers.ChoiceField(choices=[15, 30, 45, 60], default=30)
    buffer_minutes = serializers.IntegerField(min_value=0, max_value=15, default=5)
    exclude_weekends = serializers.BooleanField(default=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attrs = super().validate(attrs)
        if attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError("end_date не може бути раніше за start_date.")
        if attrs["work_end_hour"] <= attrs["work_start_hour"]:
            raise serializers.ValidationError(
                "work_end_hour повинен бути більшим за work_start_hour."
            )

        b_start = attrs.get("break_start_hour")
        b_end = attrs.get("break_end_hour")
        if (b_start is None) != (b_end is None):
            raise serializers.ValidationError("Потрібно вказати обидва поля перерви або жодного.")
        if b_start is not None and b_end is not None and b_end <= b_start:
            raise serializers.ValidationError(
                "break_end_hour повинен бути більшим за break_start_hour."
            )
        return attrs
