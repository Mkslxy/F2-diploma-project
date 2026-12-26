"""AES-256-GCM authenticated encryption for sensitive medical notes."""

from __future__ import annotations

import base64
import hashlib
import logging
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings

logger = logging.getLogger(__name__)
PREFIX = "enc:v1:"


def _resolve_aes_key() -> bytes:
    raw_key = getattr(settings, "MEDICAL_NOTES_AES_KEY", "") or ""
    if raw_key:
        try:
            decoded = base64.b64decode(raw_key)
            if len(decoded) == 32:
                return decoded
        except Exception as exc:
            logger.debug("Fallback to SHA-256 key derivation for AES key: %s", exc)
        return hashlib.sha256(raw_key.encode("utf-8")).digest()

    if getattr(settings, "TESTING", False) or getattr(settings, "DEBUG", False):
        return hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()

    raise RuntimeError("MEDICAL_NOTES_AES_KEY must be configured in production.")


def encrypt_medical_notes(plaintext: str | None) -> str | None:
    """Encrypt clinical notes using AES-256-GCM with a random 96-bit nonce."""
    if plaintext is None or plaintext == "":
        return plaintext
    if plaintext.startswith(PREFIX):
        return plaintext

    key = _resolve_aes_key()
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
    token = base64.b64encode(nonce + ciphertext).decode("ascii")
    return f"{PREFIX}{token}"


def decrypt_medical_notes(stored_value: str | None) -> str | None:
    """Decrypt AES-256-GCM encrypted clinical notes."""
    if stored_value is None or stored_value == "":
        return stored_value
    if not stored_value.startswith(PREFIX):
        return stored_value

    key = _resolve_aes_key()
    raw = base64.b64decode(stored_value[len(PREFIX) :])
    nonce, ciphertext = raw[:12], raw[12:]
    plaintext_bytes = AESGCM(key).decrypt(nonce, ciphertext, None)
    return plaintext_bytes.decode("utf-8")
