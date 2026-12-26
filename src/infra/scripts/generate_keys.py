"""Generate local RS256 JWT keys, AES-256-GCM key, and .env from .env.example."""

from __future__ import annotations

import base64
import secrets
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def main() -> None:
    src_dir = Path(__file__).resolve().parents[2]
    keys_dir = src_dir / "keys"
    keys_dir.mkdir(parents=True, exist_ok=True)

    private_path = keys_dir / "jwt_private.pem"
    public_path = keys_dir / "jwt_public.pem"

    if not private_path.exists() or not public_path.exists():
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        public_pem = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        private_path.write_bytes(private_pem)
        public_path.write_bytes(public_pem)
        print(f"Generated RS256 keypair in {keys_dir}")
    else:
        print(f"RS256 keypair already exists in {keys_dir}")

    env_path = src_dir / ".env"
    example_path = src_dir / ".env.example"
    if not env_path.exists() and example_path.exists():
        aes_key = base64.b64encode(secrets.token_bytes(32)).decode("ascii")
        django_secret = secrets.token_urlsafe(48)
        db_password = secrets.token_urlsafe(18)

        content = example_path.read_text(encoding="utf-8")
        content = content.replace("replace-with-generated-django-secret", django_secret)
        content = content.replace("replace-with-local-db-password", db_password)
        content = content.replace("replace-with-32-byte-base64-key", aes_key)
        env_path.write_text(content, encoding="utf-8")
        print(f"Initialized local environment file at {env_path}")
    elif env_path.exists():
        print(f"Environment file already exists at {env_path}")


if __name__ == "__main__":
    main()
