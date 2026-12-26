"""Role-Based Access Control (RBAC) permissions."""

from __future__ import annotations

from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from apps.accounts.models import UserRole


class IsClinicManager(BasePermission):
    message = "Доступ дозволено лише ролі ClinicManager."

    def has_permission(self, request: Request, view: Any) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.CLINIC_MANAGER
        )


class IsClinicStaff(BasePermission):
    message = "Доступ дозволено лише персоналу реєстратури або керівнику клініки."

    def has_permission(self, request: Request, view: Any) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in (UserRole.REGISTRAR, UserRole.CLINIC_MANAGER)
        )


class IsDoctorOrManager(BasePermission):
    message = "Доступ дозволено лише лікарю або керівнику клініки."

    def has_permission(self, request: Request, view: Any) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in (UserRole.DOCTOR, UserRole.CLINIC_MANAGER)
        )
