"""Pytest fixtures with isolated FakeRedis clients and multi-role MedCenter fixtures."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import fakeredis
import pytest
from rest_framework.test import APIClient

from apps.accounts.jwt_service import issue_token_pair
from apps.accounts.models import User, UserRole
from apps.clinic.models import Department, Doctor, Patient, Room
from apps.common.redis_client import set_redis_clients_for_tests
from apps.scheduling.models import ScheduleSlot, SlotStatus


@pytest.fixture(autouse=True)
def fake_redis() -> tuple[fakeredis.FakeStrictRedis, fakeredis.FakeStrictRedis]:
    lock_client = fakeredis.FakeStrictRedis(decode_responses=True)
    cache_client = fakeredis.FakeStrictRedis(decode_responses=True)
    set_redis_clients_for_tests(lock_client, cache_client)
    yield lock_client, cache_client
    lock_client.flushall()
    cache_client.flushall()
    set_redis_clients_for_tests(None, None)


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def auth_client() -> Any:
    def _make(user: User) -> APIClient:
        client = APIClient()
        access_token, _, _ = issue_token_pair(user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        return client

    return _make


@pytest.fixture
def clinic_users(db: Any) -> dict[str, Any]:
    password = "TestPassword123!"
    manager = User.objects.create_user(
        email="manager@test.local", password=password, role=UserRole.CLINIC_MANAGER
    )
    registrar = User.objects.create_user(
        email="registrar@test.local", password=password, role=UserRole.REGISTRAR
    )
    doc_user_1 = User.objects.create_user(
        email="doc1@test.local", password=password, role=UserRole.DOCTOR
    )
    doc_user_2 = User.objects.create_user(
        email="doc2@test.local", password=password, role=UserRole.DOCTOR
    )
    pat_user_1 = User.objects.create_user(
        email="pat1@test.local", password=password, role=UserRole.PATIENT
    )
    pat_user_2 = User.objects.create_user(
        email="pat2@test.local", password=password, role=UserRole.PATIENT
    )

    department = Department.objects.create(name="Кардіологія", description="Серцево-судинний центр")
    room_1 = Room.objects.create(room_number="101", department=department, floor=1)
    room_2 = Room.objects.create(room_number="102", department=department, floor=1)

    doctor_1 = Doctor.objects.create(
        user=doc_user_1,
        department=department,
        room=room_1,
        full_name="Лікар Перший",
        specialty="Кардіолог",
        room_number="101",
        default_slot_minutes=30,
        buffer_minutes=5,
    )
    doctor_2 = Doctor.objects.create(
        user=doc_user_2,
        department=department,
        room=room_2,
        full_name="Лікар Другий",
        specialty="Кардіолог",
        room_number="102",
        default_slot_minutes=30,
        buffer_minutes=5,
    )
    patient_1 = Patient.objects.create(
        user=pat_user_1,
        full_name="Пацієнт Перший",
        phone="+380671234567",
        email=pat_user_1.email,
        birth_date=date(1995, 4, 12),
    )
    patient_2 = Patient.objects.create(
        user=pat_user_2,
        full_name="Пацієнт Другий",
        phone="+380509876543",
        email=pat_user_2.email,
        birth_date=date(1990, 8, 22),
    )

    base_day = datetime.now(UTC).replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(
        days=1
    )
    slot_1 = ScheduleSlot.objects.create(
        doctor=doctor_1,
        start_time=base_day,
        end_time=base_day + timedelta(minutes=30),
        status=SlotStatus.FREE,
    )
    slot_2 = ScheduleSlot.objects.create(
        doctor=doctor_1,
        start_time=base_day + timedelta(minutes=35),
        end_time=base_day + timedelta(minutes=65),
        status=SlotStatus.FREE,
    )
    slot_doc2 = ScheduleSlot.objects.create(
        doctor=doctor_2,
        start_time=base_day,
        end_time=base_day + timedelta(minutes=30),
        status=SlotStatus.FREE,
    )

    return {
        "password": password,
        "manager": manager,
        "registrar": registrar,
        "doc_user_1": doc_user_1,
        "doc_user_2": doc_user_2,
        "pat_user_1": pat_user_1,
        "pat_user_2": pat_user_2,
        "department": department,
        "room_1": room_1,
        "room_2": room_2,
        "doctor_1": doctor_1,
        "doctor_2": doctor_2,
        "patient_1": patient_1,
        "patient_2": patient_2,
        "slot_1": slot_1,
        "slot_2": slot_2,
        "slot_doc2": slot_doc2,
    }
