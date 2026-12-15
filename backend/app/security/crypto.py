from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import get_settings


class SecretEncryptionError(Exception):
    """Raised when encryption keys are missing or decryption fails."""


def _build_multi_fernet(keys: list[str] | None = None) -> MultiFernet:
    key_list = keys if keys is not None else get_settings().encryption_key_list
    if not key_list:
        raise SecretEncryptionError("ENCRYPTION_KEYS is not configured.")
    fernets = [Fernet(k.encode("utf-8")) for k in key_list]
    return MultiFernet(fernets)


def encrypt_secret(plaintext: str, keys: list[str] | None = None) -> str:
    """Encrypt plaintext using the primary Fernet key."""
    mf = _build_multi_fernet(keys)
    return mf.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str, keys: list[str] | None = None) -> str:
    """Decrypt ciphertext using any configured Fernet key (supports key rotation)."""
    mf = _build_multi_fernet(keys)
    try:
        return mf.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise SecretEncryptionError("Invalid encryption token or key mismatch.") from exc


def rotate_secret(ciphertext: str, keys: list[str] | None = None) -> str:
    """Re-encrypt ciphertext under the current primary Fernet key."""
    mf = _build_multi_fernet(keys)
    try:
        return mf.rotate(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise SecretEncryptionError("Cannot rotate token: invalid ciphertext or key.") from exc
