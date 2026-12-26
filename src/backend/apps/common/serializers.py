"""Strict DTO validation mixin preventing Mass Assignment (BOPLA)."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers


class StrictDTOMixin:
    """Reject unknown input keys (equivalent to JSON Schema additionalProperties: false)."""

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        initial = getattr(self, "initial_data", None)
        if isinstance(initial, dict):
            allowed = set(self.fields.keys()) - {
                name for name, field in self.fields.items() if field.read_only
            }
            unexpected = sorted(set(initial.keys()) - allowed)
            if unexpected:
                raise serializers.ValidationError(
                    {key: "Недозволене або read-only поле запиту." for key in unexpected}
                )
        return super().validate(attrs)  # type: ignore[misc]
