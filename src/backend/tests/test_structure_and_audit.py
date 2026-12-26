"""Tests for clinical structure, slot generator, immutable audit log, healthcheck, and demo seed."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from unittest.mock import patch

import pytest
from django.core.management import call_command
from redis.exceptions import ConnectionError as RedisConnectionError

from apps.clinic.models import Department
from apps.scheduling.models import AuditActionType, AuditLog


def test_health_check_up_and_redis_down(
    db: Any,
    api_client: Any,
    fake_redis: Any,
) -> None:
    lock_redis, _ = fake_redis
    ok_res = api_client.get("/api/v1/health")
    assert ok_res.status_code == 200
    assert ok_res.json()["postgres"] == "up"
    assert ok_res.json()["redis"] == "up"

    with patch.object(lock_redis, "ping", side_effect=RedisConnectionError("down")):
        down_res = api_client.get("/api/v1/health")
    assert down_res.status_code == 503
    assert down_res.json()["details"]["redis"] == "down"


def test_clinical_structure_and_slot_generator(
    auth_client: Any,
    clinic_users: dict[str, Any],
) -> None:
    mgr_client = auth_client(clinic_users["manager"])
    pat_client = auth_client(clinic_users["pat_user_1"])

    assert (
        pat_client.post("/api/v1/departments", {"name": "Хірургія"}, format="json").status_code
        == 403
    )

    dept_res = mgr_client.post(
        "/api/v1/departments",
        {"name": "Офтальмологія", "description": "Діагностика зору"},
        format="json",
    )
    assert dept_res.status_code == 201
    dept_id = dept_res.json()["id"]

    room_res = mgr_client.post(
        "/api/v1/rooms",
        {"room_number": "305", "department_id": dept_id, "floor": 3},
        format="json",
    )
    assert room_res.status_code == 201

    doc_res = mgr_client.post(
        "/api/v1/doctors",
        {
            "email": "eye@medcenter.local",
            "password": "DoctorPassword123!",
            "full_name": "Коваль Олена Вікторівна",
            "specialty": "Офтальмолог",
            "room_number": "305",
            "department_id": dept_id,
            "room_id": room_res.json()["id"],
            "default_slot_minutes": 30,
            "buffer_minutes": 10,
        },
        format="json",
    )
    assert doc_res.status_code == 201
    new_doc_id = doc_res.json()["id"]

    # List structure endpoints (including department_name & patients lookup for clinic staff)
    assert pat_client.get("/api/v1/departments").json()["total"] >= 2
    rooms_res = pat_client.get(f"/api/v1/rooms?department_id={dept_id}").json()
    assert rooms_res["total"] == 1
    assert rooms_res["items"][0]["department_name"] == "Офтальмологія"
    assert pat_client.get("/api/v1/doctors?specialty=Офтальмолог").json()["total"] == 1
    assert pat_client.get("/api/v1/patients").status_code == 403
    reg_patients = auth_client(clinic_users["registrar"]).get("/api/v1/patients?search=Перший")
    assert reg_patients.status_code == 200
    assert reg_patients.json()["total"] == 1

    monday = date(2027, 1, 4)
    gen_payload = {
        "start_date": monday.isoformat(),
        "end_date": (monday + timedelta(days=1)).isoformat(),
        "work_start_hour": 9,
        "work_end_hour": 17,
        "break_start_hour": 13,
        "break_end_hour": 14,
        "slot_minutes": 30,
        "buffer_minutes": 10,
        "exclude_weekends": True,
    }
    gen_res = mgr_client.post(
        f"/api/v1/doctors/{new_doc_id}/slots/generate", gen_payload, format="json"
    )
    assert gen_res.status_code == 201
    assert gen_res.json()["created_count"] > 0

    gen_again = mgr_client.post(
        f"/api/v1/doctors/{new_doc_id}/slots/generate", gen_payload, format="json"
    )
    assert gen_again.status_code == 201
    assert gen_again.json()["created_count"] == 0
    assert gen_again.json()["skipped_count"] == gen_res.json()["created_count"]


def test_audit_log_immutability_and_manager_access(
    auth_client: Any,
    clinic_users: dict[str, Any],
) -> None:
    log = AuditLog.objects.create(
        performed_by=clinic_users["manager"],
        action_type=AuditActionType.SYSTEM_CHECK,
        ip_address="127.0.0.1",
        details={"ok": True},
    )

    log.action_type = "TAMPERED"
    with pytest.raises(PermissionError):
        log.save()
    with pytest.raises(PermissionError):
        log.delete()

    pat_client = auth_client(clinic_users["pat_user_1"])
    mgr_client = auth_client(clinic_users["manager"])
    assert pat_client.get("/api/v1/audit-logs").status_code == 403
    res = mgr_client.get("/api/v1/audit-logs")
    assert res.status_code == 200
    assert res.json()["total"] >= 1
    first_log = res.json()["items"][0]
    assert first_log["performed_by_email"] == clinic_users["manager"].email
    assert first_log["performed_by_role"] == "ClinicManager"


def test_seed_demo_command_is_idempotent(db: Any) -> None:
    call_command("seed_demo")
    first_count = Department.objects.count()
    assert first_count >= 2
    call_command("seed_demo")
    assert Department.objects.count() == first_count
