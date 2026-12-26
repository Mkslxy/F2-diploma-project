"""Argon2id password hasher configured per AppSec specification (m=64 MiB, t=3, p=4)."""

from django.contrib.auth.hashers import Argon2PasswordHasher


class AppSecArgon2PasswordHasher(Argon2PasswordHasher):
    time_cost = 3
    memory_cost = 65536
    parallelism = 4
