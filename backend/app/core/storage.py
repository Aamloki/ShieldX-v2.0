from __future__ import annotations

import base64
import hashlib
import os
import secrets
from pathlib import Path
from typing import Tuple

from .config import settings

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore

    CRYPTO_AVAILABLE = True
except Exception:
    AESGCM = None
    CRYPTO_AVAILABLE = False

MAGIC_PREFIX = b"SXENC1:"


class SecureStorage:
    """
    Document storage with optional AES-256-GCM encryption at rest.

    Never claims encryption is enabled unless a valid key AND cryptography
    backend are actively configured.
    """

    def __init__(self, root_dir: Path | None = None, raw_key: str | None = None) -> None:
        self.root_dir = (root_dir or settings.storage_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self._key_bytes = self._derive_key(raw_key if raw_key is not None else settings.storage_encryption_key)

    @staticmethod
    def _derive_key(raw_key: str | None) -> bytes | None:
        if not raw_key:
            return None
        # Derive a stable 32-byte AES-256 key via SHA-256 of the configured secret/key material
        try:
            decoded = base64.urlsafe_b64decode(raw_key.encode("utf-8"))
            if len(decoded) == 32:
                return decoded
        except Exception:
            pass
        return hashlib.sha256(raw_key.encode("utf-8")).digest()

    @property
    def encryption_active(self) -> bool:
        return bool(CRYPTO_AVAILABLE and self._key_bytes is not None)

    @property
    def status(self) -> dict:
        if self.encryption_active:
            return {
                "encryption_at_rest": True,
                "cipher": "AES-256-GCM",
                "mode": "encrypted",
                "message": "Documents are encrypted at rest with AES-256-GCM.",
            }
        if not CRYPTO_AVAILABLE and self._key_bytes is not None:
            return {
                "encryption_at_rest": False,
                "cipher": None,
                "mode": "plaintext_missing_library",
                "message": "STORAGE_ENCRYPTION_KEY is set, but 'cryptography' library is not installed.",
            }
        return {
            "encryption_at_rest": False,
            "cipher": None,
            "mode": "plaintext_unconfigured",
            "message": "STORAGE_ENCRYPTION_KEY is not configured; files are stored without app-level encryption.",
        }

    def _safe_path(self, rel_path: str) -> Path:
        target = (self.root_dir / rel_path).resolve()
        try:
            target.relative_to(self.root_dir)
        except ValueError as exc:
            raise ValueError("Invalid storage path (directory traversal blocked).") from exc
        return target

    def save_bytes(
        self,
        data: bytes,
        *,
        request_id: str,
        suffix: str,
        subdir: str = "documents",
    ) -> Tuple[str, bool, str]:
        """Save bytes and return (relative_storage_path, is_encrypted, sha256_hex)."""
        safe_suffix = suffix.lower() if suffix.startswith(".") else f".{suffix.lower()}"
        safe_req = "".join(c for c in request_id if c.isalnum() or c in "-_")
        filename = f"{secrets.token_hex(12)}{safe_suffix}"
        rel_path = f"{subdir}/{safe_req}/{filename}"
        full_path = self._safe_path(rel_path)
        full_path.parent.mkdir(parents=True, exist_ok=True)

        sha256_hex = hashlib.sha256(data).hexdigest()

        if self.encryption_active and AESGCM is not None and self._key_bytes is not None:
            nonce = os.urandom(12)
            aes = AESGCM(self._key_bytes)
            ct = aes.encrypt(nonce, data, rel_path.encode("utf-8"))
            payload = MAGIC_PREFIX + nonce + ct
            full_path.write_bytes(payload)
            return rel_path, True, sha256_hex

        full_path.write_bytes(data)
        return rel_path, False, sha256_hex

    def read_bytes(self, rel_path: str) -> bytes:
        full_path = self._safe_path(rel_path)
        if not full_path.exists() or not full_path.is_file():
            raise FileNotFoundError("Stored document not found.")
        raw = full_path.read_bytes()
        if raw.startswith(MAGIC_PREFIX):
            if not self.encryption_active or AESGCM is None or self._key_bytes is None:
                raise RuntimeError("Encrypted file cannot be read because decryption key or library is unavailable.")
            body = raw[len(MAGIC_PREFIX) :]
            nonce, ct = body[:12], body[12:]
            aes = AESGCM(self._key_bytes)
            return aes.decrypt(nonce, ct, rel_path.encode("utf-8"))
        return raw

    def delete(self, rel_path: str) -> bool:
        try:
            full_path = self._safe_path(rel_path)
            if full_path.exists() and full_path.is_file():
                full_path.unlink()
                return True
        except Exception:
            return False
        return False

    def exists(self, rel_path: str) -> bool:
        try:
            return self._safe_path(rel_path).is_file()
        except Exception:
            return False


secure_storage = SecureStorage()
