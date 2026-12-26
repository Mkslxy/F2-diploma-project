"""Security, Argon2id, RS256 JWT, RBAC, Mass Assignment, AES-256-GCM, and rate-limit tests."""

from __future__ import annotations

from typing import Any

import jwt
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.jwt_service import get_public_key
from apps.common.crypto import decrypt_medical_notes, encrypt_medical_notes


def test_argon2id_hashing_parameters(clinic_users: dict[str, Any]) -> None:
    user = clinic_users["pat_user_1"]
    assert user.password.startswith("argon2$argon2id$v=19$m=65536,t=3,p=4$")


def test_jwt_token_obtain_refresh_me_and_logout(
    api_client: APIClient,
    clinic_users: dict[str, Any],
) -> None:
    res = api_client.post(
        "/api/v1/auth/token",
        {"email": clinic_users["pat_user_1"].email, "password": clinic_users["password"]},
        format="json",
    )
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == 900
    decoded = jwt.decode(
        body["access_token"], get_public_key(), algorithms=["RS256"], issuer="medcenter-api"
    )
    assert decoded["role"] == "Patient"

    refresh_cookie = res.cookies.get("medcenter_refresh")
    assert refresh_cookie is not None
    assert refresh_cookie["httponly"] is True
    assert refresh_cookie["samesite"] == "Strict"

    # Access /auth/me
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access_token']}")
    me_res = api_client.get("/api/v1/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["patient_id"] == str(clinic_users["patient_1"].id)

    # Refresh token rotation
    old_refresh_val = refresh_cookie.value
    refresh_res = api_client.post("/api/v1/auth/refresh")
    assert refresh_res.status_code == 200
    new_access = refresh_res.json()["access_token"]
    assert new_access != body["access_token"]

    # Old refresh token must be blacklisted
    replay_client = APIClient()
    replay_client.cookies["medcenter_refresh"] = old_refresh_val
    replay_res = replay_client.post("/api/v1/auth/refresh")
    assert replay_res.status_code == 401

    # Logout revokes current tokens
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_access}")
    logout_res = api_client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 204
    assert api_client.get("/api/v1/auth/me").status_code == 401


def test_mass_assignment_rejected_as_invalid_dto(
    auth_client: Any,
    clinic_users: dict[str, Any],
) -> None:
    client = auth_client(clinic_users["pat_user_1"])
    res = client.post(
        f"/api/v1/schedule/slots/{clinic_users['slot_1'].id}/hold",
        {"patient_id": str(clinic_users["patient_1"].id), "role": "ClinicManager"},
        format="json",
    )
    assert res.status_code == 400
    assert res.json()["error_code"] == "INVALID_DTO"


def test_aes_256_gcm_medical_notes_roundtrip() -> None:
    secret_note = "Гіпертонічна хвороба II ст., призначено еналаприл 5мг."
    encrypted = encrypt_medical_notes(secret_note)
    assert encrypted is not None
    assert encrypted.startswith("enc:v1:")
    assert secret_note not in encrypted
    assert decrypt_medical_notes(encrypted) == secret_note


@override_settings(RATE_LIMIT_AUTH_PER_MIN=3)
def test_auth_rate_limiting_returns_429(
    api_client: APIClient,
    clinic_users: dict[str, Any],
) -> None:
    headers = {"HTTP_X_ENABLE_RATELIMIT": "1"}
    payload = {"email": clinic_users["pat_user_1"].email, "password": "WrongPassword123"}
    for _ in range(3):
        r = api_client.post("/api/v1/auth/token", payload, format="json", **headers)
        assert r.status_code == 401

    blocked = api_client.post("/api/v1/auth/token", payload, format="json", **headers)
    assert blocked.status_code == 429
    assert blocked.json()["error_code"] == "RATE_LIMIT_EXCEEDED"
