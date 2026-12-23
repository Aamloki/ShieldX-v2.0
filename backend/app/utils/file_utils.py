from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Tuple

from fastapi import UploadFile

from ..core.config import settings

DOCUMENT_EXT = {"jpg", "jpeg", "png", "pdf", "webp"}
SELFIE_EXT = {"jpg", "jpeg", "png", "webp"}
EVIDENCE_EXT = {"jpg", "jpeg", "png", "pdf", "webp", "txt", "csv"}
MAX_FILE_SIZE = settings.max_upload_bytes

EXT_TO_MIME = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "pdf": "application/pdf",
    "webp": "image/webp",
    "txt": "text/plain",
    "csv": "text/csv",
}


def allowed_file(filename: str, *, selfie: bool = False, evidence: bool = False) -> bool:
    if not filename:
        return False
    ext = Path(filename).suffix.lower().lstrip(".")
    if selfie:
        return ext in SELFIE_EXT
    if evidence:
        return ext in EVIDENCE_EXT
    return ext in DOCUMENT_EXT


def detect_mime_from_bytes(data: bytes, fallback_filename: str = "") -> str:
    """Detect real file MIME type strictly via magic bytes (never trusting extensions for binaries)."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "application/octet-stream"


def verify_magic_bytes(data: bytes, filename: str, *, selfie: bool = False, evidence: bool = False) -> Tuple[bool, str, str]:
    """Validate file content matches an allowed type. Returns (ok, detected_mime, error_message)."""
    if not data:
        return False, "application/octet-stream", "Uploaded file is empty."
    if len(data) > MAX_FILE_SIZE:
        mb = MAX_FILE_SIZE // (1024 * 1024)
        return False, "application/octet-stream", f"File exceeds the {mb} MB size limit."

    ext = Path(filename).suffix.lower().lstrip(".")
    detected = detect_mime_from_bytes(data, filename)

    if selfie:
        if detected not in {"image/jpeg", "image/png", "image/webp"}:
            return False, detected, "Selfie must be a valid JPG, PNG, or WebP image."
        return True, detected, ""

    if evidence and ext in {"txt", "csv"}:
        # Reject binary executables disguised as text
        if b"\x00" in data[:1024]:
            return False, "application/octet-stream", "Text/CSV evidence file contains invalid binary data."
        return True, EXT_TO_MIME[ext], ""

    allowed_mimes = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
    if detected not in allowed_mimes:
        return False, detected, "File content does not match a valid JPG, PNG, WebP, or PDF file."

    return True, detected, ""


def secure_filename(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".pdf", ".webp", ".txt", ".csv"}:
        ext = ".bin"
    return secrets.token_hex(16) + ext


async def read_upload_bytes(upload_file: UploadFile, max_bytes: int | None = None) -> bytes:
    limit = max_bytes or MAX_FILE_SIZE
    chunks: list[bytes] = []
    total = 0
    try:
        while chunk := await upload_file.read(1024 * 1024):
            total += len(chunk)
            if total > limit:
                mb = limit // (1024 * 1024)
                raise ValueError(f"File exceeds the {mb} MB limit.")
            chunks.append(chunk)
    finally:
        await upload_file.close()
    return b"".join(chunks)


async def save_upload_file_tmp(upload_file: UploadFile, tmp_dir: str) -> str:
    data = await read_upload_bytes(upload_file)
    path = os.path.join(tmp_dir, secure_filename(upload_file.filename or "upload"))
    with open(path, "wb") as buffer:
        buffer.write(data)
    return path
