"""Standardized OpenAPI ErrorResponse exceptions and DRF exception handler."""

from __future__ import annotations

from typing import Any

from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.response import Response


class MedCenterAPIError(APIException):
    """Base domain/API exception mapped directly to OpenAPI ErrorResponse."""

    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "API_ERROR"
    default_detail = "Помилка обробки запиту."

    def __init__(
        self,
        message: str | None = None,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.error_code = error_code or self.error_code
        self.details = details
        super().__init__(detail=message or self.default_detail)


class InvalidDTOError(MedCenterAPIError):
    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "INVALID_DTO"
    default_detail = "Некоректні вхідні параметри запиту."


class UnauthorizedError(MedCenterAPIError):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "UNAUTHORIZED"
    default_detail = "Необхідна автентифікація."


class ForbiddenError(MedCenterAPIError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "FORBIDDEN"
    default_detail = "Недостатньо прав доступу."


class ResourceNotFoundError(MedCenterAPIError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "NOT_FOUND"
    default_detail = "Запитаний ресурс не знайдено."


class ConflictError(MedCenterAPIError):
    status_code = status.HTTP_409_CONFLICT
    error_code = "CONFLICT"
    default_detail = "Конфлікт стану ресурсу."


class TooManyRequestsError(MedCenterAPIError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code = "RATE_LIMIT_EXCEEDED"
    default_detail = "Перевищено ліміт запитів."


class DatabaseTransactionError(MedCenterAPIError):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "DB_TRANSACTION_FAILED"
    default_detail = "Тимчасова помилка транзакції бази даних."


class ServiceUnavailableError(MedCenterAPIError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "REDIS_UNAVAILABLE"
    default_detail = "Сервіс тимчасово недоступний."


def _map_drf_exception_code(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return "INVALID_DTO"
    if isinstance(exc, NotAuthenticated | AuthenticationFailed):
        return "UNAUTHORIZED"
    if isinstance(exc, PermissionDenied):
        return "FORBIDDEN"
    if isinstance(exc, NotFound):
        return "NOT_FOUND"
    return "API_ERROR"


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    from rest_framework.views import exception_handler

    if isinstance(exc, MedCenterAPIError):
        payload: dict[str, Any] = {
            "error_code": exc.error_code,
            "message": str(exc.detail),
        }
        if exc.details:
            payload["details"] = exc.details
        return Response(payload, status=exc.status_code)

    response = exception_handler(exc, context)
    if response is None:
        return None

    details = response.data if isinstance(response.data, dict) else {"errors": response.data}
    message = str(details.get("detail", "Помилка валідації або доступу."))
    payload = {
        "error_code": _map_drf_exception_code(exc),
        "message": message,
        "details": details,
    }
    return Response(payload, status=response.status_code)
