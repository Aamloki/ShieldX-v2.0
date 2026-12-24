from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from .audit import AuditLog
from .audit_service import (
    _audit_backup_dir,
    _calculate_event_hash,
    _canonical_event_data,
    get_external_anchor_status,
    normalize_timestamp_iso,
    read_latest_anchor,
    verify_manifest_signature,
)
from .database import SessionLocal


def verify_audit_chain_db(db: Session) -> dict[str, Any]:
    """
    Verify integrity of the SHA-256 hash-linked, tamper-evident audit trail:
      1. Recompute every event hash from canonical payload (UTC normalized).
      2. Verify previous_hash link continuity across every consecutive row.
      3. Check monotonic sequence numbers to detect deleted/inserted rows.
      4. Compare against latest backup anchor hash, backup file SHA-256, and
         optional HMAC-SHA256 manifest signature when AUDIT_HMAC_KEY is set.
    Note: This detects modification, deletion, and link breaks, but is NOT
    unconditionally tamper-proof against an attacker with full write access to
    both the database and local anchor storage without external WORM storage.
    """
    rows = db.query(AuditLog).order_by(AuditLog.id.asc()).all()
    checked_at = datetime.now(timezone.utc).isoformat()
    external_status = get_external_anchor_status()

    if not rows:
        anchor = read_latest_anchor()
        truncation_detected = bool(anchor and (anchor.get("event_count") or 0) > 0)
        return {
            "overall_status": "FAIL" if truncation_detected else "EMPTY",
            "valid": not truncation_detected,
            "total_events": 0,
            "passed_events": 0,
            "failed_count": 0,
            "failed_events": [],
            "anchor_check": {
                "anchor_present": bool(anchor),
                "passed": not truncation_detected,
                "hmac_verified": None,
                "backup_file_verified": None,
                "message": (
                    f"CRITICAL: Audit table is empty, but backup anchor expected {anchor['event_count']} events!"
                    if truncation_detected
                    else "No audit events recorded yet."
                ),
            },
            "external_anchoring": external_status,
            "checked_at": checked_at,
        }

    previous_hash: str | None = None
    prev_seq: int | None = None
    failures: list[dict[str, Any]] = []
    passed = 0

    for row in rows:
        ts_iso = normalize_timestamp_iso(row.timestamp)
        canonical = _canonical_event_data(
            sequence_no=row.sequence_no,
            event_id=row.event_id,
            request_id=row.request_id,
            actor_id=row.actor_id,
            actor_username=row.actor_username,
            actor_role=row.actor_role,
            ip_address=row.ip_address,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            action=row.action,
            result=row.result,
            document_hash=row.document_hash,
            before_state=row.before_state,
            after_state=row.after_state,
            details=row.details,
            timestamp=ts_iso,
            previous_hash=row.previous_hash,
        )
        expected_hash = _calculate_event_hash(canonical)
        hash_ok = expected_hash == row.event_hash
        chain_ok = row.previous_hash == previous_hash
        seq_ok = True
        if row.sequence_no is not None and prev_seq is not None:
            seq_ok = row.sequence_no == prev_seq + 1

        if hash_ok and chain_ok and seq_ok:
            passed += 1
        else:
            reasons = []
            if not hash_ok:
                reasons.append("HASH_MISMATCH")
            if not chain_ok:
                reasons.append("BROKEN_CHAIN_LINK")
            if not seq_ok:
                reasons.append("SEQUENCE_GAP")
            failures.append({
                "id": row.id,
                "sequence_no": row.sequence_no,
                "event_id": row.event_id,
                "action": row.action,
                "timestamp": ts_iso,
                "issues": reasons,
            })

        previous_hash = row.event_hash
        if row.sequence_no is not None:
            prev_seq = row.sequence_no

    # Independent anchor backup verification (catches full truncation, head rewrite, or altered backup file)
    anchor = read_latest_anchor()
    anchor_ok = True
    hmac_verified: bool | None = None
    backup_file_verified: bool | None = None
    anchor_msg = "No backup anchor created yet."
    if anchor:
        sig_ok, sig_msg = verify_manifest_signature(anchor)
        hmac_verified = sig_ok
        if not sig_ok:
            anchor_ok = False
            anchor_msg = sig_msg
        elif anchor.get("backup_file") and anchor.get("backup_file_sha256"):
            backup_path = _audit_backup_dir() / str(anchor["backup_file"])
            if backup_path.exists():
                actual_sha = hashlib.sha256(backup_path.read_bytes()).hexdigest()
                backup_file_verified = actual_sha == anchor["backup_file_sha256"]
                if not backup_file_verified:
                    anchor_ok = False
                    anchor_msg = f"TAMPER WARNING: Backup file {anchor['backup_file']} SHA-256 does not match manifest."
        if anchor_ok and anchor.get("head_event_id"):
            target_id = anchor["head_event_id"]
            target_hash = anchor["head_event_hash"]
            matching = next((r for r in rows if r.event_id == target_id), None)
            if matching is None:
                anchor_ok = False
                anchor_msg = f"TAMPER WARNING: Anchored event {target_id[:12]} from backup {anchor.get('backup_id')} is missing from database."
            elif matching.event_hash != target_hash:
                anchor_ok = False
                anchor_msg = f"TAMPER WARNING: Anchored event {target_id[:12]} hash differs from backup {anchor.get('backup_id')}."
            else:
                anchor_msg = (
                    f"Anchor verified against backup {anchor.get('backup_id')} "
                    f"({anchor.get('event_count')} events anchored)."
                )

    valid = (len(failures) == 0) and anchor_ok
    return {
        "overall_status": "PASS" if valid else "FAIL",
        "valid": valid,
        "total_events": len(rows),
        "passed_events": passed,
        "failed_count": len(failures),
        "failed_events": failures[:50],
        "head_event_hash": rows[-1].event_hash,
        "head_sequence_no": rows[-1].sequence_no,
        "anchor_check": {
            "anchor_present": bool(anchor),
            "passed": anchor_ok,
            "hmac_verified": hmac_verified,
            "backup_file_verified": backup_file_verified,
            "message": anchor_msg,
        },
        "external_anchoring": external_status,
        "checked_at": checked_at,
    }


def verify_audit_chain() -> bool:
    db = SessionLocal()
    try:
        report = verify_audit_chain_db(db)
        print("=== SHIELDX AUDIT INTEGRITY CHECK ===")
        print(f"STATUS: {report['overall_status']} | EVENTS: {report['passed_events']}/{report['total_events']}")
        print(f"ANCHOR: {report['anchor_check']['message']}")
        for f in report.get("failed_events", []):
            print(f"  FAIL event id={f['id']} action={f['action']} issues={','.join(f['issues'])}")
        return bool(report["valid"])
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(0 if verify_audit_chain() else 1)
