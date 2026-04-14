"""There is no key rotation: changing ENCRYPTION_KEY makes stored secrets unreadable until the store reconnects."""

from __future__ import annotations

import logging

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings

logger = logging.getLogger(__name__)


class EncryptionNotConfiguredError(RuntimeError):
    """Raised when an encryption operation is attempted without ENCRYPTION_KEY."""


class TokenDecryptionError(RuntimeError):
    """Raised when stored ciphertext cannot be decrypted."""


_fernet: Fernet | None = None
_fernet_key: str | None = None


def _get_fernet() -> Fernet:
    global _fernet, _fernet_key

    key = get_settings().ENCRYPTION_KEY
    if not key:
        raise EncryptionNotConfiguredError(
            "ENCRYPTION_KEY is not set. Generate one with:\n"
            '  python -c "from cryptography.fernet import Fernet; '
            'print(Fernet.generate_key().decode())"'
        )

    if _fernet is None or _fernet_key != key:
        try:
            _fernet = Fernet(key.encode() if isinstance(key, str) else key)
        except (ValueError, TypeError) as exc:
            raise EncryptionNotConfiguredError(
                "ENCRYPTION_KEY is not a valid Fernet key (32 url-safe base64 bytes)."
            ) from exc
        _fernet_key = key

    return _fernet


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        raise ValueError("Refusing to encrypt an empty secret.")
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str) -> str:
    if not ciphertext:
        raise TokenDecryptionError("Stored secret is empty.")
    try:
        return _get_fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken as exc:
        logger.error(
            "Secret decryption failed — ENCRYPTION_KEY likely rotated. "
            "The affected integration must be reconnected."
        )
        raise TokenDecryptionError(
            "Stored credential could not be decrypted. Please reconnect the integration."
        ) from exc
