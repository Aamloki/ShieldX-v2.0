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

MAGIC_V1 = b"SXENC1:"
MAGIC_V2 = b"SXENC2:"  # SXENC2:<8-byte key_id>:<12-byte nonce>:<ciphertext+tag>
KEY_ID_LEN = 8
NONCE_LEN = 12


def _derive_key_and_id(raw_key: str) -> tuple[bytes, bytes]:
    """Derive a 32-byte AES-256 key and a non-sensitive 8-byte key identifier."""
    key_bytes: bytes | None = None
    try:
        decoded = base64.urlsafe_b64decode(raw_key.encode("utf-8"))
        if len(decoded) == 32:
            key_bytes = decoded
    except Exception:
        pass
    if key_bytes is None:
        key_bytes = hashlib.sha256(raw_key.encode("utf-8")).digest()
    key_id = hashlib.sha256(b"shieldx-key-id:" + key_bytes).digest()[:KEY_ID_LEN]
    return key_bytes, key_id


class SecureStorage:
    """
    Document storage with AES-256-GCM encryption at rest and multi-key rotation.

    - Writes versioned `SXENC2:` envelopes tagged with a non-sensitive key ID.
    - Reads `SXENC2:` (selecting key by ID from primary + previous keys) and
      legacy `SXENC1:` envelopes transparently.
    - When `require_encryption=True` (always true in production), refuses to
      write or read plaintext documents and never silently falls back.
    """

    def __init__(
        self,
        root_dir: Path | None = None,
        raw_key: str | None = None,
        previous_keys: list[str] | None = None,
        require_encryption: bool | None = None,
    ) -> None:
        self.root_dir = (root_dir or settings.storage_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self._require_encryption = (
            settings.require_encryption if require_encryption is None else bool(require_encryption)
        )

        primary = (settings.storage_encryption_key if raw_key is None else raw_key).strip()
        prev_list = (
            settings.storage_encryption_previous_keys if previous_keys is None else list(previous_keys)
        )

        self._primary_key: bytes | None = None
        self._primary_key_id: bytes | None = None
        self._keyring: dict[bytes, bytes] = {}
        self._ordered_keys: list[bytes] = []

        if primary:
            kb, kid = _derive_key_and_id(primary)
            self._primary_key = kb
            self._primary_key_id = kid
            self._keyring[kid] = kb
            self._ordered_keys.append(kb)

        for pk in prev_list:
            pk = (pk or "").strip()
            if not pk:
                continue
            kb, kid = _derive_key_and_id(pk)
            if kid not in self._keyring:
                self._keyring[kid] = kb
                self._ordered_keys.append(kb)

    @property
    def encryption_active(self) -> bool:
        return bool(CRYPTO_AVAILABLE and self._primary_key is not None and self._primary_key_id is not None)

    @property
    def active_key_id(self) -> str | None:
        return self._primary_key_id.hex() if self._primary_key_id else None

    @property
    def status(self) -> dict:
        prev_count = max(0, len(self._keyring) - (1 if self._primary_key is not None else 0))
        if self.encryption_active:
            return {
                "encryption_at_rest": True,
                "required": self._require_encryption,
                "cipher": "AES-256-GCM",
                "envelope": "SXENC2",
                "mode": "encrypted",
                "active_key_id": self.active_key_id,
                "previous_key_count": prev_count,
                "message": "Documents are encrypted at rest with AES-256-GCM (SXENC2 key-ring enabled).",
            }
        if not CRYPTO_AVAILABLE and self._primary_key is not None:
            return {
                "encryption_at_rest": False,
                "required": self._require_encryption,
                "cipher": None,
                "envelope": None,
                "mode": "plaintext_missing_library",
                "active_key_id": None,
                "previous_key_count": 0,
                "message": "STORAGE_ENCRYPTION_KEY is set, but 'cryptography' library is not installed.",
            }
        return {
            "encryption_at_rest": False,
            "required": self._require_encryption,
            "cipher": None,
            "envelope": None,
            "mode": "plaintext_unconfigured",
            "active_key_id": None,
            "previous_key_count": 0,
            "message": "STORAGE_ENCRYPTION_KEY is not configured; app-level encryption is inactive (forbidden in production).",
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

        if self.encryption_active and AESGCM is not None and self._primary_key is not None and self._primary_key_id is not None:
            nonce = os.urandom(NONCE_LEN)
            aes = AESGCM(self._primary_key)
            ct = aes.encrypt(nonce, data, rel_path.encode("utf-8"))
            payload = MAGIC_V2 + self._primary_key_id + nonce + ct
            full_path.write_bytes(payload)
            return rel_path, True, sha256_hex

        if self._require_encryption:
            raise RuntimeError(
                "Refusing to persist document in plaintext: mandatory encryption at rest is not active."
            )

        full_path.write_bytes(data)
        return rel_path, False, sha256_hex

    def read_bytes(self, rel_path: str) -> bytes:
        full_path = self._safe_path(rel_path)
        if not full_path.exists() or not full_path.is_file():
            raise FileNotFoundError("Stored document not found.")
        raw = full_path.read_bytes()

        if raw.startswith(MAGIC_V2):
            if not CRYPTO_AVAILABLE or AESGCM is None or not self._keyring:
                raise RuntimeError("Encrypted file cannot be decrypted: encryption backend or key ring unavailable.")
            body = raw[len(MAGIC_V2) :]
            key_id = body[:KEY_ID_LEN]
            nonce = body[KEY_ID_LEN : KEY_ID_LEN + NONCE_LEN]
            ct = body[KEY_ID_LEN + NONCE_LEN :]
            kb = self._keyring.get(key_id)
            if kb is None:
                raise RuntimeError(
                    f"Encrypted document requires key ID '{key_id.hex()}', which is not present in the configured key ring."
                )
            return AESGCM(kb).decrypt(nonce, ct, rel_path.encode("utf-8"))

        if raw.startswith(MAGIC_V1):
            if not CRYPTO_AVAILABLE or AESGCM is None or not self._ordered_keys:
                raise RuntimeError("Encrypted file cannot be decrypted: encryption backend or key ring unavailable.")
            body = raw[len(MAGIC_V1) :]
            nonce, ct = body[:NONCE_LEN], body[NONCE_LEN:]
            aad = rel_path.encode("utf-8")
            last_err: Exception | None = None
            for kb in self._ordered_keys:
                try:
                    return AESGCM(kb).decrypt(nonce, ct, aad)
                except Exception as exc:
                    last_err = exc
            raise RuntimeError("Failed to decrypt legacy SXENC1 document with configured key ring.") from last_err

        if self._require_encryption:
            raise RuntimeError("Plaintext document read blocked because mandatory encryption is enforced.")
        return raw

    def reencrypt_file(self, rel_path: str) -> tuple[bool, str]:
        """Re-encrypt an existing stored file under the current primary key (SXENC2)."""
        if not self.encryption_active or AESGCM is None or self._primary_key is None or self._primary_key_id is None:
            raise RuntimeError("Cannot rotate encryption: primary AES-256-GCM key is not active.")
        full_path = self._safe_path(rel_path)
        raw = full_path.read_bytes()
        if raw.startswith(MAGIC_V2):
            cur_id = raw[len(MAGIC_V2) : len(MAGIC_V2) + KEY_ID_LEN]
            if cur_id == self._primary_key_id:
                return False, cur_id.hex()
        # Decrypt using current key ring (allow plaintext migration explicitly inside rotate script)
        prev_req = self._require_encryption
        self._require_encryption = False
        try:
            plaintext = self.read_bytes(rel_path)
        finally:
            self._require_encryption = prev_req

        nonce = os.urandom(NONCE_LEN)
        ct = AESGCM(self._primary_key).encrypt(nonce, plaintext, rel_path.encode("utf-8"))
        tmp_path = full_path.with_suffix(full_path.suffix + ".rot.tmp")
        tmp_path.write_bytes(MAGIC_V2 + self._primary_key_id + nonce + ct)
        tmp_path.replace(full_path)
        return True, self._primary_key_id.hex()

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
