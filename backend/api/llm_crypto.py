"""At-rest encryption for user-supplied LLM API keys.

Keys are encrypted with Fernet (AES-128-CBC + HMAC) under a key derived
from ``LLM_CONFIG_ENCRYPTION_KEY`` if set, else from ``SECRET_KEY`` — so
the stored ciphertext is only as durable as that secret: rotating it makes
previously stored LLM keys undecryptable (callers surface this as
"re-enter your key", never as a crash or a silent demo fallback).

Plaintext keys exist only transiently in memory (request handling and the
resolved runtime config). Nothing in this module logs key material.
"""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from backend.config.settings import settings


def _fernet() -> Fernet:
    material = (settings.LLM_CONFIG_ENCRYPTION_KEY or settings.SECRET_KEY or "").encode()
    if len(material) < 16:
        raise RuntimeError("SECRET_KEY/LLM_CONFIG_ENCRYPTION_KEY too short to encrypt stored credentials")
    digest = hashlib.sha256(material).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_key(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt_key(ciphertext: str) -> str:
    """Decrypt a stored key. Raises ``ValueError`` if undecryptable."""
    try:
        return _fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken as exc:
        raise ValueError(
            "Stored LLM API key cannot be decrypted (encryption secret changed?). Re-enter the key."
        ) from exc


def mask_key(plaintext: str | None) -> str | None:
    """Display mask revealing only the last 4 characters."""
    if not plaintext:
        return None
    return f"••••{plaintext[-4:]}" if len(plaintext) > 4 else "••••"
