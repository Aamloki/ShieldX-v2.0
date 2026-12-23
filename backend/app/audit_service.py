from __future__ import annotations

import hashlib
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


def create_audit_backup(db: Session) -> dict[str, Any]:
    """
    Write an independent, checksummed JSONL snapshot of the entire audit chain
    plus a manifest file storing the anchor head hash for tamper/truncation detection.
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
    manifest = {
        "backup_id": stamp,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "event_count": len(rows),
        "head_sequence_no": head_event.sequence_no if head_event else 0,
        "head_event_id": head_event.event_id if head_event else None,
        "head_event_hash": head_event.event_hash if head_event else None,
        "backup_file": data_file.name,
        "backup_file_sha256": file_sha256,
    }
    manifest_file.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Update rolling latest anchor
    latest_anchor = backup_dir / "latest_anchor.json"
    latest_anchor.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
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
    anchor_file = _audit_backup_dir() / "latest_anchor.json"
    if not anchor_file.exists():
        return None
    try:
        return json.loads(anchor_file.read_text(encoding="utf-8"))
    except Exception:
        return None
