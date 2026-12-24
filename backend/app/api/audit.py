from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..audit import AuditLog
from ..audit_service import (
    create_audit_event,
    create_audit_backup,
    get_external_anchor_status,
    list_audit_backups,
)
from ..audit_verify import verify_audit_chain_db
from ..database import get_db
from ..models import ensure_utc
from ..rbac import AuthenticatedUser, require_permission

router = APIRouter(tags=["Audit & Integrity"])


@router.get("/api/v1/audit/logs")
def get_audit_logs(
    q: str | None = Query(None, max_length=120),
    action: str | None = Query(None, max_length=128),
    actor_role: str | None = Query(None, max_length=32),
    result: str | None = Query(None, max_length=64),
    request_id: str | None = Query(None, max_length=64),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=200),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("audit")),
):
    query = db.query(AuditLog)
    if action and action != "All":
        query = query.filter(AuditLog.action == action)
    if actor_role and actor_role != "All":
        query = query.filter(AuditLog.actor_role == actor_role)
    if result and result != "All":
        query = query.filter(AuditLog.result == result)
    if request_id:
        query = query.filter(or_(AuditLog.request_id == request_id, AuditLog.entity_id == request_id))
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                AuditLog.action.ilike(like),
                AuditLog.actor_username.ilike(like),
                AuditLog.actor_id.ilike(like),
                AuditLog.request_id.ilike(like),
                AuditLog.details.ilike(like),
                AuditLog.entity_id.ilike(like),
            )
        )

    total = query.count()
    rows = (
        query.order_by(AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    actions_list = [r[0] for r in db.query(AuditLog.action).distinct().order_by(AuditLog.action.asc()).all()]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "available_actions": actions_list,
        "items": [
            {
                "id": r.id,
                "sequence_no": r.sequence_no,
                "event_id": r.event_id,
                "request_id": r.request_id,
                "actor_id": r.actor_id,
                "actor_username": r.actor_username or r.actor_id,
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
                "timestamp": ensure_utc(r.timestamp).isoformat() if r.timestamp else None,
                "previous_hash": r.previous_hash,
                "event_hash": r.event_hash,
            }
            for r in rows
        ],
    }


@router.get("/api/v1/audit/verify")
def verify_audit_integrity(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("verify_audit")),
):
    report = verify_audit_chain_db(db)
    create_audit_event(
        db,
        action="AUDIT_INTEGRITY_CHECK",
        result=report["overall_status"],
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="audit_chain",
        entity_id=report.get("head_event_hash"),
        details=f"checked={report['total_events']};passed={report['passed_events']};anchor_ok={report['anchor_check']['passed']}",
    )
    db.commit()
    return report


@router.post("/api/v1/audit/backup")
def trigger_audit_backup(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("manage_settings")),
):
    manifest = create_audit_backup(db)
    create_audit_event(
        db,
        action="AUDIT_BACKUP_CREATED",
        result="SUCCESS",
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="audit_backup",
        entity_id=manifest["backup_id"],
        document_hash=manifest["backup_file_sha256"],
        details=f"event_count={manifest['event_count']};file={manifest['backup_file']}",
    )
    db.commit()
    return {"status": "backup_created", "manifest": manifest, "timestamp": datetime.now(timezone.utc).isoformat()}


@router.get("/api/v1/audit/backups")
def get_audit_backups(
    user: AuthenticatedUser = Depends(require_permission("audit")),
):
    return {
        "backups": list_audit_backups(),
        "external_anchoring": get_external_anchor_status(),
    }
