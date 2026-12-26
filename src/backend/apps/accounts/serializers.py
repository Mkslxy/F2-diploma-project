"""Strict DTO serializers for authentication and user profile."""

from __future__ import annotations

from rest_framework import serializers

from apps.common.serializers import StrictDTOMixin


class TokenObtainRequestSerializer(StrictDTOMixin, serializers.Serializer):
    email = serializers.EmailField(max_length=255)
    password = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)
