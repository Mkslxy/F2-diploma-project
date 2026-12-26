"""Idempotent demo data seeder for defense presentation and local development."""

from __future__ import annotations

import os
from datetime import UTC, date, datetime, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User, UserRole
from apps.analytics.models import WorkloadMetric
from apps.analytics.tasks import compute_doctor_day_metrics
from apps.clinic.models import Department, Doctor, Patient, Room
from apps.clinic.services import SlotGeneratorService
from apps.common.crypto import encrypt_medical_notes
from apps.scheduling.models import (
    Appointment,
    AppointmentStatus,
    AuditActionType,
    AuditLog,
    ScheduleSlot,
    SlotStatus,
)


class Command(BaseCommand):
    help = "Seed idempotent demo clinic data (roles, doctors, slots, appointments, metrics)."

    @transaction.atomic
    def handle(self, *args: object, **options: object) -> None:
        if Department.objects.exists():
            self.stdout.write("Demo data already seeded; skipping.")
            return

        demo_password = os.getenv("DEMO_USER_PASSWORD", "MedCenter2026!")

        manager = User.objects.create_user(
            email="manager@medcenter.local",
            password=demo_password,
            role=UserRole.CLINIC_MANAGER,
        )
        User.objects.create_user(
            email="registrar@medcenter.local",
            password=demo_password,
            role=UserRole.REGISTRAR,
        )
        patient_user_1 = User.objects.create_user(
            email="patient1@medcenter.local",
            password=demo_password,
            role=UserRole.PATIENT,
        )
        patient_user_2 = User.objects.create_user(
            email="patient2@medcenter.local",
            password=demo_password,
            role=UserRole.PATIENT,
        )

        patient1 = Patient.objects.create(
            user=patient_user_1,
            full_name="Коваленко Марія Іванівна",
            phone="+380671112233",
            email=patient_user_1.email,
            birth_date=date(1996, 5, 14),
        )
        patient2 = Patient.objects.create(
            user=patient_user_2,
            full_name="Шевченко Тарас Сергійович",
            phone="+380503334455",
            email=patient_user_2.email,
            birth_date=date(1989, 11, 2),
        )

        dept_cardio = Department.objects.create(
            name="Кардіологія",
            description="Діагностика та профілактика серцево-судинних захворювань",
        )
        dept_neuro = Department.objects.create(
            name="Неврологія",
            description="Консультації та реабілітація неврологічного профілю",
        )

        room_101 = Room.objects.create(room_number="101", department=dept_cardio, floor=1)
        room_102 = Room.objects.create(room_number="102", department=dept_cardio, floor=1)
        room_204 = Room.objects.create(room_number="204", department=dept_neuro, floor=2)

        doc_user_1 = User.objects.create_user(
            email="doctor.cardio1@medcenter.local",
            password=demo_password,
            role=UserRole.DOCTOR,
        )
        doc_user_2 = User.objects.create_user(
            email="doctor.cardio2@medcenter.local",
            password=demo_password,
            role=UserRole.DOCTOR,
        )
        doc_user_3 = User.objects.create_user(
            email="doctor.neuro@medcenter.local",
            password=demo_password,
            role=UserRole.DOCTOR,
        )

        doc1 = Doctor.objects.create(
            user=doc_user_1,
            department=dept_cardio,
            room=room_101,
            full_name="Мельник Олександр Петрович",
            specialty="Кардіолог",
            room_number="101",
            default_slot_minutes=30,
            buffer_minutes=5,
        )
        doc2 = Doctor.objects.create(
            user=doc_user_2,
            department=dept_cardio,
            room=room_102,
            full_name="Бондар Ірина Василівна",
            specialty="Кардіолог",
            room_number="102",
            default_slot_minutes=30,
            buffer_minutes=5,
        )
        doc3 = Doctor.objects.create(
            user=doc_user_3,
            department=dept_neuro,
            room=room_204,
            full_name="Савченко Дмитро Олегович",
            specialty="Невролог",
            room_number="204",
            default_slot_minutes=30,
            buffer_minutes=10,
        )

        today = datetime.now(UTC).date()
        end_day = today + timedelta(days=6)
        for doc in (doc1, doc2, doc3):
            SlotGeneratorService.generate_slots(
                doctor_id=doc.id,
                start_date=today,
                end_date=end_day,
                work_start_hour=9,
                work_end_hour=17,
                break_start_hour=13,
                break_end_hour=14,
                slot_minutes=doc.default_slot_minutes,
                buffer_minutes=doc.buffer_minutes,
                exclude_weekends=False,
            )

        # Book several slots for doc1 so heuristic balancer prefers doc2 (lower load)
        doc1_slots = list(ScheduleSlot.objects.filter(doctor=doc1).order_by("start_time")[:4])
        for idx, slot in enumerate(doc1_slots):
            slot.status = SlotStatus.BOOKED
            slot.save(update_fields=["status", "updated_at"])
            app_status = (
                AppointmentStatus.COMPLETED
                if idx == 0
                else AppointmentStatus.NO_SHOW
                if idx == 1
                else AppointmentStatus.SCHEDULED
            )
            app = Appointment.objects.create(
                slot=slot,
                patient=patient1 if idx % 2 == 0 else patient2,
                status=app_status,
                visit_reason="Плановий кардіологічний огляд та ЕКГ",
                medical_notes=(
                    encrypt_medical_notes("АТ 120/80, ритм синусовий, скарг немає.")
                    if app_status == AppointmentStatus.COMPLETED
                    else None
                ),
            )
            AuditLog.objects.create(
                appointment=app,
                performed_by=patient_user_1 if idx % 2 == 0 else patient_user_2,
                action_type=AuditActionType.APPOINTMENT_CREATED,
                old_status=None,
                new_status=AppointmentStatus.SCHEDULED,
                ip_address="127.0.0.1",
                details={"seed": True},
            )
            if app_status == AppointmentStatus.COMPLETED:
                AuditLog.objects.create(
                    appointment=app,
                    performed_by=doc_user_1,
                    action_type=AuditActionType.STATUS_CHANGED,
                    old_status=AppointmentStatus.SCHEDULED,
                    new_status=AppointmentStatus.IN_PROGRESS,
                    ip_address="127.0.0.1",
                    details={"seed": True},
                )
                AuditLog.objects.create(
                    appointment=app,
                    performed_by=doc_user_1,
                    action_type=AuditActionType.STATUS_CHANGED,
                    old_status=AppointmentStatus.IN_PROGRESS,
                    new_status=AppointmentStatus.COMPLETED,
                    ip_address="127.0.0.1",
                    details={"seed": True},
                )
            elif app_status == AppointmentStatus.NO_SHOW:
                AuditLog.objects.create(
                    appointment=app,
                    performed_by=doc_user_1,
                    action_type=AuditActionType.STATUS_CHANGED,
                    old_status=AppointmentStatus.SCHEDULED,
                    new_status=AppointmentStatus.NO_SHOW,
                    ip_address="127.0.0.1",
                    details={"seed": True},
                )

        # Book 1 slot for doc2 to demonstrate gap-filling & workload balancing
        doc2_slots = list(ScheduleSlot.objects.filter(doctor=doc2).order_by("start_time")[:2])
        if len(doc2_slots) >= 2:
            doc2_slots[1].status = SlotStatus.BOOKED
            doc2_slots[1].save(update_fields=["status", "updated_at"])
            app2 = Appointment.objects.create(
                slot=doc2_slots[1],
                patient=patient2,
                status=AppointmentStatus.SCHEDULED,
                visit_reason="Первинна консультація кардіолога",
            )
            AuditLog.objects.create(
                appointment=app2,
                performed_by=manager,
                action_type=AuditActionType.APPOINTMENT_CREATED,
                old_status=None,
                new_status=AppointmentStatus.SCHEDULED,
                ip_address="127.0.0.1",
                details={"seed": True},
            )

        for doc in (doc1, doc2, doc3):
            for offset in range(7):
                day = today + timedelta(days=offset)
                metrics = compute_doctor_day_metrics(str(doc.id), day)
                WorkloadMetric.objects.update_or_create(
                    doctor=doc,
                    report_date=day,
                    defaults=metrics,
                )

        self.stdout.write(self.style.SUCCESS("Seeded MedCenter demo database successfully."))
