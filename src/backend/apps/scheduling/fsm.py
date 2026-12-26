"""Finite State Machine (FSM) governing Appointment lifecycle transitions."""

from __future__ import annotations

from apps.common.exceptions import ConflictError


class AppointmentStateMachine:
    """Deterministic FSM per SRS-FUN-05 and FR-BOK-04."""

    ALLOWED_TRANSITIONS: dict[str, set[str]] = {
        "SCHEDULED": {"IN_PROGRESS", "CANCELLED", "NO_SHOW"},
        "IN_PROGRESS": {"COMPLETED", "CANCELLED", "NO_SHOW"},
        "COMPLETED": set(),
        "CANCELLED": set(),
        "NO_SHOW": set(),
    }

    @classmethod
    def validate_transition(cls, current_status: str, new_status: str) -> None:
        allowed = cls.ALLOWED_TRANSITIONS.get(current_status, set())
        if new_status not in allowed:
            raise ConflictError(
                f"Неприпустимий перехід статусу прийому: {current_status} -> {new_status}.",
                error_code="INVALID_FSM_TRANSITION",
                details={"current_status": current_status, "new_status": new_status},
            )
