"""RS256 asymmetric JWT issuance, verification, and Redis blacklist revocation."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.conf import settings
from redis.exceptions import RedisError

from apps.common.exceptions import UnauthorizedError
from apps.common.redis_client import get_lock_redis

_ephemeral_keys: tuple[bytes, bytes] | None = None


def _get_ephemeral_test_keys() -> tuple[bytes, bytes]:
    global _ephemeral_keys
    if _ephemeral_keys is None:
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        priv = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        pub = key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        _ephemeral_keys = (priv, pub)
    return _ephemeral_keys


@lru_cache(maxsize=2)
def _load_key_bytes(path_str: str, is_private: bool) -> bytes:
    path = Path(path_str)
    if path.exists():
        return path.read_bytes()
    if getattr(settings, "TESTING", False) or getattr(settings, "DEBUG", False):
        priv, pub = _get_ephemeral_test_keys()
        return priv if is_private else pub
    raise RuntimeError(f"JWT key file not found at {path_str}")


def get_private_key() -> bytes:
    return _load_key_bytes(settings.JWT_PRIVATE_KEY_PATH, True)


def get_public_key() -> bytes:
    return _load_key_bytes(settings.JWT_PUBLIC_KEY_PATH, False)


def issue_token_pair(user: Any) -> tuple[str, str, int]:
    """Generate RS256 Access JWT (15 min) and Refresh JWT (7 days)."""
    now = datetime.now(UTC)
    access_ttl = int(settings.JWT_ACCESS_TTL_SECONDS)
    refresh_ttl = int(settings.JWT_REFRESH_TTL_SECONDS)

    patient_profile = getattr(user, "patient_profile", None)
    doctor_profile = getattr(user, "doctor_profile", None)

    base_claims: dict[str, Any] = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "patient_id": str(patient_profile.id) if patient_profile else None,
        "doctor_id": str(doctor_profile.id) if doctor_profile else None,
        "iss": "medcenter-api",
        "iat": int(now.timestamp()),
    }

    access_payload = {
        **base_claims,
        "jti": str(uuid.uuid4()),
        "token_type": "access",
        "exp": int((now + timedelta(seconds=access_ttl)).timestamp()),
    }
    refresh_payload = {
        **base_claims,
        "jti": str(uuid.uuid4()),
        "token_type": "refresh",
        "exp": int((now + timedelta(seconds=refresh_ttl)).timestamp()),
    }

    private_key = get_private_key()
    access_token = jwt.encode(access_payload, private_key, algorithm="RS256")
    refresh_token = jwt.encode(refresh_payload, private_key, algorithm="RS256")
    return access_token, refresh_token, access_ttl


def verify_jwt_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """Validate RS256 signature, expiration, token_type, and Redis revocation list."""
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            get_public_key(),
            algorithms=["RS256"],
            issuer="medcenter-api",
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Невалідний або протермінований JWT-токен.") from exc

    if payload.get("token_type") != expected_type:
        raise UnauthorizedError("Некоректний тип JWT-токена.")

    jti = payload.get("jti")
    if jti:
        try:
            if get_lock_redis().get(f"jwt:revoked:{jti}"):
                raise UnauthorizedError("Токен було відкликано.")
        except RedisError:
            pass

    return payload


def revoke_jwt_token(token: str) -> None:
    """Add token JTI to Redis blacklist until its natural expiration."""
    try:
        payload = jwt.decode(
            token,
            get_public_key(),
            algorithms=["RS256"],
            issuer="medcenter-api",
        )
    except jwt.PyJWTError:
        return

    jti = payload.get("jti")
    exp = payload.get("exp")
    if not jti or not exp:
        return

    remaining = max(1, int(exp - datetime.now(UTC).timestamp()))
    try:
        get_lock_redis().set(f"jwt:revoked:{jti}", "1", ex=remaining)
    except RedisError:
        pass
