"""Rotate stored document encryption to the active STORAGE_ENCRYPTION_KEY (SXENC2).

Usage:
  1. Keep your old key in STORAGE_ENCRYPTION_PREVIOUS_KEYS (comma-separated).
  2. Put the new 32-byte base64url or >=32-char random key in STORAGE_ENCRYPTION_KEY.
  3. Back up your storage directory and database BEFORE rotating.
  4. Run: python scripts/rotate_key.py
  5. Verify retrieval of older & newer documents, then remove the old key from STORAGE_ENCRYPTION_PREVIOUS_KEYS.

Never prints or logs any encryption key material or document plaintext.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.core.config import validate_encryption_key  # noqa: E402
from backend.app.core.storage import secure_storage  # noqa: E402
from backend.app.database import SessionLocal  # noqa: E402
from backend.app.models import CaseDocument  # noqa: E402


def main() -> int:
    ok, err = validate_encryption_key(
        __import__("os").getenv("STORAGE_ENCRYPTION_KEY")
    )
    if not ok:
        print(f"REFUSED: {err}")
        return 1
    if not secure_storage.encryption_active:
        print("REFUSED: AES-256-GCM encryption is not active.")
        return 1

    print(f"Active key ID: {secure_storage.active_key_id}")
    rotated = 0
    already = 0
    missing = 0
    errors = 0

    db = SessionLocal()
    try:
        docs = db.query(CaseDocument).all()
        for doc in docs:
            doc_failed = False
            primary_present = False
            for rel in (doc.storage_path, doc.preview_storage_path):
                if not rel:
                    continue
                if not secure_storage.exists(rel):
                    missing += 1
                    continue
                if rel == doc.storage_path:
                    primary_present = True
                try:
                    did_rotate, _ = secure_storage.reencrypt_file(rel)
                    if did_rotate:
                        rotated += 1
                    else:
                        already += 1
                except Exception as exc:
                    errors += 1
                    doc_failed = True
                    print(f"ERROR rotating doc id={doc.id}: {type(exc).__name__}")
            if primary_present and not doc_failed:
                doc.is_encrypted = True
        db.commit()
    finally:
        db.close()

    print(f"Rotation complete: rotated={rotated}, already_current={already}, missing={missing}, errors={errors}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
