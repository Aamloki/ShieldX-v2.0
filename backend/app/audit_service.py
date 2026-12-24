from __future__ import annotations

import hashlib
import hmac
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from .audit import AuditLog
from .core.config import settings
from .models import ensure_utc

_audit_lock = threading.Lock()


def _canonical_event_data(
    *,
    sequence_no: int | None,
    event_id: str,
    request_id: str | None,
    actor_id: str | None,
    actor_username: str | None,
    actor_role: str | None,
    ip_address: str | None,
    entity_type: str | None,
    entity_id: str | None,
    action: str,
    result: str,
    document_hash: str | None,
    before_state: Any,
    after_state: Any,
    details: str | None,
    timestamp: str,
    previous_hash: str | None,
) -> str:
    data = {
        "sequence_no": sequence_no,
        "event_id": event_id,
        "request_id": request_id,
        "actor_id": actor_id,
        "actor_username": actor_username,
        "actor_role": actor_role,
        "ip_address": ip_address,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "action": action,
        "result": result,
        "document_hash": document_hash,
        "before_state": before_state,
        "after_state": after_state,
        "details": details,
        "timestamp": timestamp,
        "previous_hash": previous_hash,
    }
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _calculate_event_hash(canonical_data: str) -> str:
    return hashlib.sha256(canonical_data.encode("utf-8")).hexdigest()


def normalize_timestamp_iso(dt: datetime) -> str:
    utc_dt = ensure_utc(dt)
    assert utc_dt is not None
    # Strip sub-second microsecond precision variance safely using canonical ISO format
    return utc_dt.replace(microsecond=(utc_dt.microsecond // 1000) * 1000).isoformat()


def create_audit_event(
    db: Session,
    *,
    action: str,
    result: str,
    request_id: str | None = None,
    actor_id: str | None = None,
    actor_username: str | None = None,
    actor_role: str | None = None,
    ip_address: str | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    document_hash: str | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    details: str | None = None,
) -> AuditLog:
    """
    Create a thread-safe, SHA-256 hash-linked, tamper-evident audit event.
    Never store raw secrets, passwords, or unmasked national IDs in audit payloads.
    """
    with _audit_lock:
        last_event = db.execute(
            select(AuditLog).order_by(AuditLog.id.desc()).limit(1)
        ).scalar_one_or_none()

        previous_hash = last_event.event_hash if last_event else None
        seq_no = ((last_event.sequence_no or last_event.id) + 1) if last_event else 1

        event_id = uuid4().hex
        now_utc = datetime.now(timezone.utc)
        now_utc = now_utc.replace(microsecond=(now_utc.microsecond // 1000) * 1000)
        ts_iso = normalize_timestamp_iso(now_utc)

        canonical = _canonical_event_data(
            sequence_no=seq_no,
            event_id=event_id,
            request_id=request_id,
            actor_id=str(actor_id) if actor_id is not None else None,
            actor_username=actor_username,
            actor_role=actor_role,
            ip_address=ip_address,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            action=action,
            result=result,
            document_hash=document_hash,
            before_state=before_state,
            after_state=after_state,
            details=details,
            timestamp=ts_iso,
            previous_hash=previous_hash,
        )
        event_hash = _calculate_event_hash(canonical)

        audit_event = AuditLog(
            sequence_no=seq_no,
            event_id=event_id,
            request_id=request_id,
            actor_id=str(actor_id) if actor_id is not None else None,
            actor_username=actor_username,
            actor_role=actor_role,
            ip_address=ip_address,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            action=action,
            result=result,
            document_hash=document_hash,
            before_state=before_state,
            after_state=after_state,
            details=details,
            timestamp=now_utc,
            previous_hash=previous_hash,
            event_hash=event_hash,
        )
        db.add(audit_event)
        db.flush()
        return audit_event


def _audit_backup_dir() -> Path:
    d = settings.backups_dir / "audit"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _separate_anchor_dir() -> Path | None:
    if settings.audit_anchor_dir is None:
        return None
    d = settings.audit_anchor_dir
    d.mkdir(parents=True, exist_ok=True)
    return d


def _manifest_signing_payload(manifest: dict[str, Any]) -> bytes:
    unsigned = {k: v for k, v in manifest.items() if k not in {"hmac_sha256", "hmac_signed"}}
    return json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")


def sign_manifest(manifest: dict[str, Any]) -> str | None:
    """Compute HMAC-SHA256 signature using the separate AUDIT_HMAC_KEY secret if configured."""
    if not settings.audit_hmac_key:
        return None
    return hmac.new(
        settings.audit_hmac_key.encode("utf-8"),
        _manifest_signing_payload(manifest),
        hashlib.sha256,
    ).hexdigest()


def verify_manifest_signature(manifest: dict[str, Any]) -> tuple[bool, str]:
    sig = manifest.get("hmac_sha256")
    if not settings.audit_hmac_key:
        if sig:
            return True, "Manifest contains HMAC signature, but AUDIT_HMAC_KEY is not configured in this environment to verify it."
        return True, "HMAC manifest signing is not configured (set AUDIT_HMAC_KEY for separate-secret signing)."
    if not sig:
        return False, "TAMPER WARNING: AUDIT_HMAC_KEY is configured, but anchor manifest is unsigned."
    expected = sign_manifest(manifest)
    if not expected or not hmac.compare_digest(expected, str(sig)):
        return False, "TAMPER WARNING: Anchor manifest HMAC-SHA256 signature is invalid."
    return True, "Anchor manifest HMAC-SHA256 signature verified."


def get_external_anchor_status() -> dict[str, Any]:
    """Return strictly truthful status of independent / external audit anchoring."""
    ext_url = settings.audit_external_anchor_url
    sep_dir = settings.audit_anchor_dir
    return {
        "hmac_signing_configured": settings.audit_hmac_configured,
        "separate_anchor_dir_configured": bool(sep_dir),
        "separate_anchor_dir": str(sep_dir) if sep_dir else None,
        "external_anchoring_configured": bool(ext_url),
        "external_anchoring_status": "CONFIGURED_NOT_AUTO_PUSHED" if ext_url else "UNAVAILABLE",
        "message": (
            "External anchor endpoint is configured; automated remote push requires an external worker/integration."
            if ext_url
            else "External immutable audit anchoring is UNAVAILABLE (AUDIT_EXTERNAL_ANCHOR_URL is not configured). "
            "Local JSONL backup anchors detect accidental/partial edits but cannot defeat an attacker with full "
            "write access to both the database and local anchor directory."
        ),
    }


def create_audit_backup(db: Session) -> dict[str, Any]:
    """
    Write a checksummed JSONL snapshot of the entire audit chain plus a manifest
    storing the anchor head hash (and optional HMAC-SHA256 signature when
    AUDIT_HMAC_KEY is configured) for tamper-evident verification.
    """
    rows = db.query(AuditLog).order_by(AuditLog.id.asc()).all()
    backup_dir = _audit_backup_dir()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    data_file = backup_dir / f"audit_backup_{stamp}.jsonl"
    manifest_file = backup_dir / f"audit_backup_{stamp}.manifest.json"

    lines: list[str] = []
    for r in rows:
        record = {
            "id": r.id,
            "sequence_no": r.sequence_no,
            "event_id": r.event_id,
            "request_id": r.request_id,
            "actor_id": r.actor_id,
            "actor_username": r.actor_username,
            "actor_role": r.actor_role,
            "ip_address": r.ip_address,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "action": r.action,
            "result": r.result,
            "document_hash": r.document_hash,
            "before_state": r.before_state,
            "after_state": r.after_state,
            "details": r.details,
            "timestamp": normalize_timestamp_iso(r.timestamp),
            "previous_hash": r.previous_hash,
            "event_hash": r.event_hash,
        }
        lines.append(json.dumps(record, sort_keys=True, ensure_ascii=False, default=str))

    content = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
    data_file.write_bytes(content)
    file_sha256 = hashlib.sha256(content).hexdigest()

    head_event = rows[-1] if rows else None
    manifest: dict[str, Any] = {
        "backup_id": stamp,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "event_count": len(rows),
        "head_sequence_no": head_event.sequence_no if head_event else 0,
        "head_event_id": head_event.event_id if head_event else None,
        "head_event_hash": head_event.event_hash if head_event else None,
        "backup_file": data_file.name,
        "backup_file_sha256": file_sha256,
        "hmac_signed": False,
    }
    sig = sign_manifest(manifest)
    if sig:
        manifest["hmac_signed"] = True
        manifest["hmac_sha256"] = sig

    manifest_text = json.dumps(manifest, indent=2)
    manifest_file.write_text(manifest_text, encoding="utf-8")

    # Update rolling latest anchor in backup dir
    latest_anchor = backup_dir / "latest_anchor.json"
    latest_anchor.write_text(manifest_text, encoding="utf-8")

    # Mirror anchor manifest to separate AUDIT_ANCHOR_DIR if configured
    sep_dir = _separate_anchor_dir()
    if sep_dir is not None:
        (sep_dir / manifest_file.name).write_text(manifest_text, encoding="utf-8")
        (sep_dir / "latest_anchor.json").write_text(manifest_text, encoding="utf-8")

    return manifest


def list_audit_backups() -> list[dict[str, Any]]:
    backup_dir = _audit_backup_dir()
    items = []
    for mp in sorted(backup_dir.glob("audit_backup_*.manifest.json"), reverse=True):
        try:
            items.append(json.loads(mp.read_text(encoding="utf-8")))
        except Exception:
            continue
    return items


def read_latest_anchor() -> dict[str, Any] | None:
    sep_dir = _separate_anchor_dir()
    candidates = []
    if sep_dir is not None:
        candidates.append(sep_dir / "latest_anchor.json")
    candidates.append(_audit_backup_dir() / "latest_anchor.json")

    for anchor_file in candidates:
        if not anchor_file.exists():
            continue
        try:
            return json.loads(anchor_file.read_text(encoding="utf-8"))
        except Exception:
            continue
    return None
