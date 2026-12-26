"""Authentication endpoints: token issuance, refresh, logout, and current user."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth import authenticate
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.jwt_service import issue_token_pair, revoke_jwt_token, verify_jwt_token
from apps.accounts.models import User
from apps.accounts.serializers import TokenObtainRequestSerializer
from apps.common.exceptions import UnauthorizedError

REFRESH_COOKIE_NAME = "medcenter_refresh"


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=int(settings.JWT_REFRESH_TTL_SECONDS),
        httponly=True,
        secure=not settings.DEBUG,
        samesite="Strict",
        path="/api/v1/auth/",
    )


class TokenObtainView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request: Request) -> Response:
        serializer = TokenObtainRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"].lower()
        password = serializer.validated_data["password"]
        user = authenticate(request=request, username=email, password=password)
        if user is None or not user.is_active:
            raise UnauthorizedError("Невірний email або пароль.")

        access_token, refresh_token, expires_in = issue_token_pair(user)
        response = Response(
            {
                "access_token": access_token,
                "token_type": "Bearer",
                "expires_in": expires_in,
            },
            status=status.HTTP_200_OK,
        )
        _set_refresh_cookie(response, refresh_token)
        return response


class TokenRefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request: Request) -> Response:
        refresh_token = request.COOKIES.get(REFRESH_COOKIE_NAME)
        if not refresh_token:
            raise UnauthorizedError("Відсутній Refresh-токен у захищеній cookie.")

        payload = verify_jwt_token(refresh_token, expected_type="refresh")
        try:
            user = User.objects.select_related("patient_profile", "doctor_profile").get(
                id=payload["sub"], is_active=True
            )
        except User.DoesNotExist as exc:
            raise UnauthorizedError("Користувача не знайдено або деактивовано.") from exc

        access_token, new_refresh_token, expires_in = issue_token_pair(user)
        revoke_jwt_token(refresh_token)
        response = Response(
            {
                "access_token": access_token,
                "token_type": "Bearer",
                "expires_in": expires_in,
            },
            status=status.HTTP_200_OK,
        )
        _set_refresh_cookie(response, new_refresh_token)
        return response


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        refresh_token = request.COOKIES.get(REFRESH_COOKIE_NAME)
        if refresh_token:
            revoke_jwt_token(refresh_token)

        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        parts = auth_header.split()
        if len(parts) == 2:
            revoke_jwt_token(parts[1])

        response = Response(status=status.HTTP_204_NO_CONTENT)
        response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/v1/auth/")
        return response


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        user: User = request.user  # type: ignore[assignment]
        patient = getattr(user, "patient_profile", None)
        doctor = getattr(user, "doctor_profile", None)
        full_name = None
        if doctor:
            full_name = doctor.full_name
        elif patient:
            full_name = patient.full_name

        return Response(
            {
                "id": str(user.id),
                "email": user.email,
                "role": user.role,
                "patient_id": str(patient.id) if patient else None,
                "doctor_id": str(doctor.id) if doctor else None,
                "full_name": full_name,
            },
            status=status.HTTP_200_OK,
        )
