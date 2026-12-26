"""DRF authentication class validating RS256 Bearer JWT tokens."""

from __future__ import annotations

from typing import Any

from rest_framework.authentication import BaseAuthentication
from rest_framework.request import Request

from apps.accounts.jwt_service import verify_jwt_token
from apps.accounts.models import User
from apps.common.exceptions import UnauthorizedError


class RS256JWTAuthentication(BaseAuthentication):
    """Inbound JWT Auth Middleware validating RS256 signature and active user."""

    keyword = "Bearer"

    def authenticate(self, request: Request) -> tuple[User, dict[str, Any]] | None:
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0] != self.keyword:
            raise UnauthorizedError("Некоректний формат заголовка Authorization.")

        payload = verify_jwt_token(parts[1], expected_type="access")
        user_id = payload.get("sub")
        try:
            user = User.objects.select_related("patient_profile", "doctor_profile").get(
                id=user_id, is_active=True
            )
        except User.DoesNotExist as exc:
            raise UnauthorizedError("Користувача не знайдено або деактивовано.") from exc

        return user, payload

    def authenticate_header(self, request: Request) -> str:
        return self.keyword
