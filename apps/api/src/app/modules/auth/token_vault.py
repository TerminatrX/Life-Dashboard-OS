"""AES-GCM token vault (architecture §8b).

OAuth tokens live in ``connected_accounts`` only as ciphertext; the key
exists solely in the api/worker environment. A leaked database dump must not
equal calendar access. Never log plaintext or key material.
"""

import base64
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

_NONCE_BYTES = 12
_KEY_BYTES = 32


class VaultError(Exception):
    """Configuration or decryption failure. Fail closed; never fall through."""


class TokenVault:
    def __init__(self, key: bytes) -> None:
        if len(key) != _KEY_BYTES:
            raise VaultError(f"TOKEN_ENCRYPTION_KEY must decode to {_KEY_BYTES} bytes")
        self._aesgcm = AESGCM(key)

    @classmethod
    def from_settings(cls) -> "TokenVault":
        raw = get_settings().token_encryption_key
        if not raw:
            raise VaultError("TOKEN_ENCRYPTION_KEY is not set (see docs/setup-google.md)")
        try:
            key = base64.urlsafe_b64decode(raw)
        except Exception as exc:
            raise VaultError("TOKEN_ENCRYPTION_KEY is not valid urlsafe base64") from exc
        return cls(key)

    def encrypt(self, plaintext: str) -> bytes:
        nonce = secrets.token_bytes(_NONCE_BYTES)
        return nonce + self._aesgcm.encrypt(nonce, plaintext.encode(), None)

    def decrypt(self, blob: bytes) -> str:
        if len(blob) <= _NONCE_BYTES:
            raise VaultError("ciphertext too short")
        try:
            plaintext = self._aesgcm.decrypt(blob[:_NONCE_BYTES], blob[_NONCE_BYTES:], None)
        except InvalidTag as exc:
            raise VaultError("decryption failed (wrong key or corrupted ciphertext)") from exc
        return plaintext.decode()
