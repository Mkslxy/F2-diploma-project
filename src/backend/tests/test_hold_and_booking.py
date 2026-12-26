"""Hold Slot (Alg 1), Hard Lock Booking (Alg 2), Rollback/Broker faults, FSM, and Reschedule."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

from django.core import mail
from django.db import DatabaseError
from kombu.exceptions import OperationalError as KombuOperationalError
from redis.exceptions import TimeoutError as RedisTimeoutError

from apps.analytics.tasks import reconcile_missed_workload
from apps.scheduling.models import Appointment, AuditLog, PendingWorkloadSync


def test_hold_slot_ttl_420_and_double_booking_conflict(
    auth_client: Any,
    clinic_users: dict[str, Any],
    fake_redis: Any,
) -> None:
    lock_redis, _ = fake_redis
    c1 = auth_client(clinic_users["pat_user_1"])
    c2 = auth_client(clinic_users["pat_user_2"])
    slot = clinic_users["slot_1"]

    res1 = c1.post(
        f"/api/v1/schedule/slots/{slot.id}/hold",
        {"patient_id": str(clinic_users["patient_1"].id)},
        format="json",
    )
    assert res1.status_code == 200
    assert res1.json()["ttl_seconds"] == 420
    assert lock_redis.ttl(f"slot:{slot.id}:hold") > 0

    day = slot.start_time.date()
    list_res = c2.get(f"/api/v1/schedule/slots?start_date={day}&end_date={day}")
    assert list_res.status_code == 200
    statuses = {item["id"]: item["status"] for item in list_res.json()["items"]}
    assert statuses[str(slot.id)] == "ON_HOLD"

    res2 = c2.post(
        f"/api/v1/schedule/slots/{slot.id}/hold",
        {"patient_id": str(clinic_users["patient_2"].id)},
        format="json",
    )
    assert res2.status_code == 409
    assert res2.json()["error_code"] == "CONFLICT_SLOT_HELD"


def test_hold_slot_idor_protection_and_redis_timeout_503(
    auth_client: Any,
    clinic_users: dict[str, Any],
    fake_redis: Any,
) -> None:
    lock_redis, _ = fake_redis
    c1 = auth_client(clinic_users["pat_user_1"])
    slot = clinic_users["slot_1"]

    idor_res = c1.post(
        f"/api/v1/schedule/slots/{slot.id}/hold",
        {"patient_id": str(clinic_users["patient_2"].id)},
        format="json",
    )
    assert idor_res.status_code == 403

    with patch.object(lock_redis, "set", side_effect=RedisTimeoutError("timeout")):
        err_res = c1.post(
            f"/api/v1/schedule/slots/{slot.id}/hold",
            {"patient_id": str(clinic_users["patient_1"].id)},
            format="json",
        )
    assert err_res.status_code == 503
    assert err_res.json()["error_code"] == "REDIS_UNAVAILABLE"


def test_happy_path_booking_fsm_and_idor(
    auth_client: Any,
    clinic_users: dict[str, Any],
    fake_redis: Any,
    django_capture_on_commit_callbacks: Any,
) -> None:
    lock_redis, _ = fake_redis
    pat_client = auth_client(clinic_users["pat_user_1"])
    doc_client = auth_client(clinic_users["doc_user_1"])
    other_doc_client = auth_client(clinic_users["doc_user_2"])
    slot = clinic_users["slot_1"]
    patient = clinic_users["patient_1"]

    assert (
        pat_client.post(
            f"/api/v1/schedule/slots/{slot.id}/hold",
            {"patient_id": str(patient.id)},
            format="json",
        ).status_code
        == 200
    )

    with django_capture_on_commit_callbacks(execute=True):
        book_res = pat_client.post(
            "/api/v1/appointments",
            {
                "slot_id": str(slot.id),
                "patient_id": str(patient.id),
                "visit_reason": "Первинна консультація кардіолога",
            },
            format="json",
        )
    assert book_res.status_code == 201
    app_data = book_res.json()
    assert app_data["status"] == "SCHEDULED"
    assert app_data["doctor_id"] == str(clinic_users["doctor_1"].id)
    assert app_data["doctor_name"] == clinic_users["doctor_1"].full_name
    assert app_data["patient_name"] == patient.full_name
    assert app_data["slot_start_time"] is not None
    assert lock_redis.get(f"slot:{slot.id}:hold") is None
    assert len(mail.outbox) >= 1

    app_id = app_data["id"]

    # IDOR checks on status update
    assert (
        other_doc_client.patch(
            f"/api/v1/appointments/{app_id}/status",
            {"new_status": "IN_PROGRESS"},
            format="json",
        ).status_code
        == 403
    )
    assert (
        pat_client.patch(
            f"/api/v1/appointments/{app_id}/status",
            {"new_status": "COMPLETED"},
            format="json",
        ).status_code
        == 403
    )

    with django_capture_on_commit_callbacks(execute=True):
        assert (
            doc_client.patch(
                f"/api/v1/appointments/{app_id}/status",
                {"new_status": "IN_PROGRESS"},
                format="json",
            ).status_code
            == 200
        )
        comp_res = doc_client.patch(
            f"/api/v1/appointments/{app_id}/status",
            {"new_status": "COMPLETED", "medical_notes": "Тиск стабільний 120/80"},
            format="json",
        )
    assert comp_res.status_code == 200
    assert comp_res.json()["medical_notes"] == "Тиск стабільний 120/80"

    db_app = Appointment.objects.get(id=app_id)
    assert db_app.medical_notes is not None and db_app.medical_notes.startswith("enc:v1:")

    pat_list = pat_client.get("/api/v1/appointments")
    assert pat_list.status_code == 200
    assert pat_list.json()["items"][0]["medical_notes"] is None

    bad_fsm = doc_client.patch(
        f"/api/v1/appointments/{app_id}/status",
        {"new_status": "CANCELLED"},
        format="json",
    )
    assert bad_fsm.status_code == 409
    assert bad_fsm.json()["error_code"] == "INVALID_FSM_TRANSITION"


def test_booking_fails_when_hold_expired_and_recovers_on_db_rollback(
    auth_client: Any,
    clinic_users: dict[str, Any],
    fake_redis: Any,
) -> None:
    lock_redis, _ = fake_redis
    pat_client = auth_client(clinic_users["pat_user_1"])
    slot = clinic_users["slot_1"]
    patient = clinic_users["patient_1"]

    no_hold = pat_client.post(
        "/api/v1/appointments",
        {"slot_id": str(slot.id), "patient_id": str(patient.id), "visit_reason": "Перевірка"},
        format="json",
    )
    assert no_hold.status_code == 409
    assert no_hold.json()["error_code"] == "HOLD_EXPIRED"

    pat_client.post(
        f"/api/v1/schedule/slots/{slot.id}/hold",
        {"patient_id": str(patient.id)},
        format="json",
    )
    with patch(
        "apps.scheduling.repositories.Appointment.objects.create",
        side_effect=DatabaseError("db timeout"),
    ):
        err_res = pat_client.post(
            "/api/v1/appointments",
            {"slot_id": str(slot.id), "patient_id": str(patient.id), "visit_reason": "Перевірка"},
            format="json",
        )
    assert err_res.status_code == 500
    assert err_res.json()["error_code"] == "DB_TRANSACTION_FAILED"
    assert Appointment.objects.count() == 0
    assert AuditLog.objects.filter(action_type="DB_TIMEOUT_ROLLBACK").exists()
    assert 0 < lock_redis.ttl(f"slot:{slot.id}:hold") <= 300


def test_broker_outage_compensation_reschedule_and_cancel(
    auth_client: Any,
    clinic_users: dict[str, Any],
    django_capture_on_commit_callbacks: Any,
) -> None:
    pat_client = auth_client(clinic_users["pat_user_1"])
    pat_client_2 = auth_client(clinic_users["pat_user_2"])
    reg_client = auth_client(clinic_users["registrar"])
    slot1 = clinic_users["slot_1"]
    slot2 = clinic_users["slot_2"]
    patient1 = clinic_users["patient_1"]
    patient2 = clinic_users["patient_2"]

    pat_client.post(
        f"/api/v1/schedule/slots/{slot1.id}/hold",
        {"patient_id": str(patient1.id)},
        format="json",
    )

    with (
        patch(
            "apps.analytics.tasks.recalc_workload.delay",
            side_effect=KombuOperationalError("down"),
        ),
        django_capture_on_commit_callbacks(execute=True),
    ):
        res = pat_client.post(
            "/api/v1/appointments",
            {
                "slot_id": str(slot1.id),
                "patient_id": str(patient1.id),
                "visit_reason": "Біль у серці",
            },
            format="json",
        )
    assert res.status_code == 201
    assert PendingWorkloadSync.objects.count() == 1
    assert reconcile_missed_workload() == 1
    assert PendingWorkloadSync.objects.count() == 0
    app_id = res.json()["id"]

    with django_capture_on_commit_callbacks(execute=True):
        resched = pat_client.post(
            f"/api/v1/appointments/{app_id}/reschedule",
            {"target_slot_id": str(slot2.id), "reason": "Зручніший час"},
            format="json",
        )
    assert resched.status_code == 200
    new_app_id = resched.json()["id"]
    assert resched.json()["slot_id"] == str(slot2.id)

    slot1.refresh_from_db()
    slot2.refresh_from_db()
    assert slot1.status == "FREE"
    assert slot2.status == "BOOKED"

    pat_client_2.post(
        f"/api/v1/schedule/slots/{slot1.id}/hold",
        {"patient_id": str(patient2.id)},
        format="json",
    )
    with django_capture_on_commit_callbacks(execute=True):
        rebook = pat_client_2.post(
            "/api/v1/appointments",
            {
                "slot_id": str(slot1.id),
                "patient_id": str(patient2.id),
                "visit_reason": "Плановий візит",
            },
            format="json",
        )
    assert rebook.status_code == 201

    # Registrar lists clinic appointments and cancels new_app_id
    reg_list = reg_client.get("/api/v1/appointments")
    assert reg_list.status_code == 200
    assert reg_list.json()["total"] >= 2

    with django_capture_on_commit_callbacks(execute=True):
        cancel_res = pat_client.patch(
            f"/api/v1/appointments/{new_app_id}/status",
            {"new_status": "CANCELLED", "cancellation_reason": "Змінились плани"},
            format="json",
        )
    assert cancel_res.status_code == 200
    slot2.refresh_from_db()
    assert slot2.status == "FREE"
