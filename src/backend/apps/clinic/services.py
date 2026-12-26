"""Domain services for clinical structure and slot schedule generation (FR-STR-01..04)."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from django.db import transaction

from apps.accounts.models import User, UserRole
from apps.clinic.models import Department, Doctor, Room
from apps.common.exceptions import ConflictError, ResourceNotFoundError
from apps.scheduling.models import ScheduleSlot, SlotStatus


class ClinicStructureService:
    @staticmethod
    def create_department(name: str, description: str = "") -> Department:
        if Department.objects.filter(name__iexact=name).exists():
            raise ConflictError(
                "Відділення з такою назвою вже існує.", error_code="DUPLICATE_DEPARTMENT"
            )
        return Department.objects.create(name=name.strip(), description=description.strip())

    @staticmethod
    def create_room(room_number: str, department_id: Any, floor: int = 1) -> Room:
        try:
            department = Department.objects.get(id=department_id)
        except Department.DoesNotExist as exc:
            raise ResourceNotFoundError("Відділення не знайдено.") from exc

        if Room.objects.filter(department=department, room_number=room_number).exists():
            raise ConflictError(
                "Такий кабінет у відділенні вже існує.", error_code="DUPLICATE_ROOM"
            )
        return Room.objects.create(
            room_number=room_number.strip(), department=department, floor=floor
        )

    @staticmethod
    @transaction.atomic
    def create_doctor(validated_data: dict[str, Any]) -> Doctor:
        email = validated_data["email"].lower()
        if User.objects.filter(email=email).exists():
            raise ConflictError(
                "Користувач із таким email вже існує.", error_code="DUPLICATE_EMAIL"
            )

        department = None
        if validated_data.get("department_id"):
            try:
                department = Department.objects.get(id=validated_data["department_id"])
            except Department.DoesNotExist as exc:
                raise ResourceNotFoundError("Відділення не знайдено.") from exc

        room = None
        if validated_data.get("room_id"):
            try:
                room = Room.objects.get(id=validated_data["room_id"])
            except Room.DoesNotExist as exc:
                raise ResourceNotFoundError("Кабінет не знайдено.") from exc

        user = User.objects.create_user(
            email=email,
            password=validated_data["password"],
            role=UserRole.DOCTOR,
        )
        return Doctor.objects.create(
            user=user,
            department=department,
            room=room,
            full_name=validated_data["full_name"].strip(),
            specialty=validated_data["specialty"].strip(),
            room_number=validated_data["room_number"].strip(),
            default_slot_minutes=validated_data.get("default_slot_minutes", 30),
            buffer_minutes=validated_data.get("buffer_minutes", 5),
        )


class SlotGeneratorService:
    """Generate configurable schedule slots with buffer and lunch breaks (FR-STR-03, FR-STR-04)."""

    @staticmethod
    @transaction.atomic
    def generate_slots(
        doctor_id: Any,
        start_date: date,
        end_date: date,
        work_start_hour: int,
        work_end_hour: int,
        slot_minutes: int,
        buffer_minutes: int,
        break_start_hour: int | None = None,
        break_end_hour: int | None = None,
        exclude_weekends: bool = True,
    ) -> dict[str, Any]:
        try:
            doctor = Doctor.objects.get(id=doctor_id, is_active=True)
        except Doctor.DoesNotExist as exc:
            raise ResourceNotFoundError("Активного лікаря не знайдено.") from exc

        step = timedelta(minutes=slot_minutes + buffer_minutes)
        duration = timedelta(minutes=slot_minutes)

        existing_ranges = list(
            ScheduleSlot.objects.filter(
                doctor=doctor,
                start_time__date__gte=start_date,
                start_time__date__lte=end_date,
            ).values_list("start_time", "end_time")
        )

        to_create: list[ScheduleSlot] = []
        skipped_count = 0
        current_day = start_date

        while current_day <= end_date:
            if exclude_weekends and current_day.weekday() >= 5:
                current_day += timedelta(days=1)
                continue

            cursor = datetime.combine(current_day, time(hour=work_start_hour), tzinfo=UTC)
            shift_end = datetime.combine(current_day, time(hour=work_end_hour), tzinfo=UTC)
            break_start = (
                datetime.combine(current_day, time(hour=break_start_hour), tzinfo=UTC)
                if break_start_hour is not None
                else None
            )
            break_end = (
                datetime.combine(current_day, time(hour=break_end_hour), tzinfo=UTC)
                if break_end_hour is not None
                else None
            )

            while cursor + duration <= shift_end:
                slot_end = cursor + duration
                if break_start and break_end and cursor < break_end and slot_end > break_start:
                    cursor = break_end
                    continue

                overlaps = any(
                    ex_start < slot_end and ex_end > cursor for ex_start, ex_end in existing_ranges
                )
                if overlaps:
                    skipped_count += 1
                else:
                    to_create.append(
                        ScheduleSlot(
                            doctor=doctor,
                            start_time=cursor,
                            end_time=slot_end,
                            status=SlotStatus.FREE,
                        )
                    )
                    existing_ranges.append((cursor, slot_end))

                cursor += step

            current_day += timedelta(days=1)

        if to_create:
            ScheduleSlot.objects.bulk_create(to_create)

        return {
            "doctor_id": str(doctor.id),
            "created_count": len(to_create),
            "skipped_count": skipped_count,
        }
