"""Хеширование паролей (pwdlib argon2 с фолбэком на pbkdf2)."""

from __future__ import annotations

import hashlib
import hmac
import os
from typing import Any

_hasher: Any = None
try:  # pragma: no cover - зависит от установленных пакетов
    from pwdlib import PasswordHash

    _hasher = PasswordHash.recommended()
except Exception:  # noqa: BLE001
    _hasher = None


class PasswordHasher:
    """Единый интерфейс хеширования и проверки паролей."""

    def hash(self, password: str) -> str:
        if _hasher is not None:
            return _hasher.hash(password)
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
        return f"pbkdf2${salt.hex()}${digest.hex()}"

    def verify(self, password: str, password_hash: str) -> bool:
        if password_hash.startswith("pbkdf2$"):
            _, salt_hex, digest_hex = password_hash.split("$", 2)
            digest = hashlib.pbkdf2_hmac(
                "sha256", password.encode(), bytes.fromhex(salt_hex), 200_000
            )
            return hmac.compare_digest(digest.hex(), digest_hex)
        if _hasher is not None:
            try:
                return _hasher.verify(password, password_hash)
            except Exception:  # noqa: BLE001
                return False
        return False
