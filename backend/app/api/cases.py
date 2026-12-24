from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from ..audit import AuditLog
from ..audit_service import create_audit_event
from ..core.privacy import mask_document_number, sanitize_filename
from ..core.storage import secure_storage
from ..database import get_db
from ..models import (
    CaseDecision,
    CaseDocument,
    IntegrationLog,
    LearningSample,
    SavedView,
    Screening,
    User,
    ensure_utc,
)
from ..rbac import AuthenticatedUser, Role, check_case_access, require_permission
from ..schemas.schemas import (
    CaseAssignRequest,
    CaseDecisionRequest,
    CaseFieldsUpdateRequest,
    CaseNoteRequest,
    CasePriorityRequest,
    CaseVerifySourceRequest,
    SavedViewCreateRequest,
)
from ..services.authorized_source_service import authorized_source_service
from ..services.report_service import generate_case_html_report, generate_case_pdf_bytes
from ..utils.file_utils import allowed_file, read_upload_bytes, verify_magic_bytes
from .serializers import (
    ALLOWED_CASE_STATUSES,
    ALLOWED_PRIORITIES,
    create_notification,
    get_system_settings,
    serialize_case_detail,
    serialize_case_summary,
)

router = APIRouter(tags=["Case Management & Review Workspace"])


def _apply_case_filters(
    query,
    *,
    q: str | None = None,
    classification: str | None = None,
    case_status: str | None = None,
    doc_type: str | None = None,
    priority: str | None = None,
    data_source: str | None = None,
    assigned_to_me: bool = False,
    assigned_reviewer_id: int | None = None,
    duplicate_only: bool = False,
    date_from: str | None = None,
    date_to: str | None = None,
    current_user_id: int | None = None,
):
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Screening.request_id.ilike(like),
                Screening.applicant_name.ilike(like),
                Screening.applicant_id_number_masked.ilike(like),
                Screening.filename.ilike(like),
                Screening.document_type.ilike(like),
            )
        )
    if classification and classification != "All":
        query = query.filter(Screening.classification == classification)
    if case_status and case_status != "All":
        query = query.filter(Screening.case_status == case_status)
    if doc_type and doc_type != "All":
        query = query.filter(Screening.document_type == doc_type)
    if priority and priority != "All":
        query = query.filter(Screening.priority == priority)
    if data_source and data_source in {"production", "demo"}:
        query = query.filter(Screening.data_source == data_source)
    if assigned_to_me and current_user_id:
        query = query.filter(Screening.assigned_reviewer_id == current_user_id)
    elif assigned_reviewer_id:
        query = query.filter(Screening.assigned_reviewer_id == assigned_reviewer_id)
    if duplicate_only:
        query = query.filter(Screening.is_duplicate_flagged.is_(True))
    if date_from:
        try:
            dt = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
            query = query.filter(Screening.created_at >= dt)
        except ValueError:
            pass
    if date_to:
        try:
            dt = datetime.fromisoformat(date_to.replace("Z", "+00:00"))
            if len(date_to) == 10:
                dt = dt.replace(hour=23, minute=59, second=59)
            query = query.filter(Screening.created_at <= dt)
        except ValueError:
            pass
    return query


@router.get("/api/v1/screenings")
def list_screenings_legacy_compatible(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
):
    rows = db.query(Screening).order_by(Screening.created_at.desc()).limit(limit).all()
    uids = {x for r in rows for x in (r.created_by_user_id, r.assigned_reviewer_id, r.reviewed_by_user_id) if x}
    names = {u.id: u.name for u in db.query(User).filter(User.id.in_(uids)).all()} if uids else {}
    return [serialize_case_summary(r, user=user, user_names=names) for r in rows]


@router.get("/api/v1/cases")
def list_cases(
    q: str | None = Query(None, max_length=120),
    classification: str | None = Query(None),
    case_status: str | None = Query(None),
    doc_type: str | None = Query(None),
    priority: str | None = Query(None),
    data_source: str | None = Query(None),
    assigned_to_me: bool = Query(False),
    assigned_reviewer_id: int | None = Query(None),
    duplicate_only: bool = Query(False),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    sort_by: str = Query("created_at"),
    sort_dir: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
):
    query = _apply_case_filters(
        db.query(Screening),
        q=q,
        classification=classification,
        case_status=case_status,
        doc_type=doc_type,
        priority=priority,
        data_source=data_source,
        assigned_to_me=assigned_to_me,
        assigned_reviewer_id=assigned_reviewer_id,
        duplicate_only=duplicate_only,
        date_from=date_from,
        date_to=date_to,
        current_user_id=user.id,
    )

    sort_col_map = {
        "created_at": Screening.created_at,
        "risk_score": Screening.risk_score,
        "priority": Screening.priority,
        "case_status": Screening.case_status,
        "applicant_name": Screening.applicant_name,
        "document_type": Screening.document_type,
    }
    col = sort_col_map.get(sort_by, Screening.created_at)
    order_fn = asc if sort_dir.lower() == "asc" else desc

    total = query.count()
    rows = query.order_by(order_fn(col), desc(Screening.id)).offset((page - 1) * page_size).limit(page_size).all()

    uids = {x for r in rows for x in (r.created_by_user_id, r.assigned_reviewer_id, r.reviewed_by_user_id) if x}
    names = {u.id: u.name for u in db.query(User).filter(User.id.in_(uids)).all()} if uids else {}

    doc_types = [r[0] for r in db.query(Screening.document_type).filter(Screening.document_type.isnot(None)).distinct().order_by(Screening.document_type.asc()).all()]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "available_doc_types": doc_types,
        "items": [serialize_case_summary(r, user=user, user_names=names) for r in rows],
    }


@router.get("/api/v1/cases/export")
def export_cases(
    format: str = Query("csv", pattern="^(csv|json)$"),
    q: str | None = Query(None),
    classification: str | None = Query(None),
    case_status: str | None = Query(None),
    doc_type: str | None = Query(None),
    priority: str | None = Query(None),
    data_source: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("export_reports")),
):
    sys_cfg = get_system_settings(db)
    mask_pii = bool(sys_cfg.get("anonymize_exports", True)) or not user.has_permission("view_unmasked_pii")

    query = _apply_case_filters(
        db.query(Screening),
        q=q,
        classification=classification,
        case_status=case_status,
        doc_type=doc_type,
        priority=priority,
        data_source=data_source,
        date_from=date_from,
        date_to=date_to,
    )
    rows = query.order_by(Screening.created_at.desc()).limit(2000).all()
    items = [serialize_case_summary(r, user=user, mask_pii=mask_pii) for r in rows]

    create_audit_event(
        db,
        action="CASES_EXPORTED",
        result="SUCCESS",
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="export",
        details=f"format={format};count={len(items)};masked={mask_pii}",
    )
    db.commit()

    if format == "json":
        payload = json.dumps({"exported_at": datetime.now(timezone.utc).isoformat(), "masked": mask_pii, "cases": items}, indent=2)
        return Response(
            content=payload,
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="shieldx_cases_export.json"'},
        )

    buf = io.StringIO()
    cols = [
        "request_id", "applicant_name", "document_type", "applicant_id_number_masked",
        "risk_score", "classification", "evidence_coverage_pct", "case_status",
        "priority", "quality_grade", "is_duplicate_flagged", "data_source", "created_at",
    ]
    writer = csv.DictWriter(buf, fieldnames=cols)
    writer.writeheader()
    for item in items:
        writer.writerow({k: item.get(k) for k in cols})
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="shieldx_cases_export.csv"'},
    )


@router.get("/api/v1/screenings/{request_id}")
@router.get("/api/v1/cases/{request_id}")
def get_case_detail(
    request_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
):
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    check_case_access(user, screening, write=False)

    payload = serialize_case_detail(screening, db, user=user)

    # Attach case-specific hash-linked audit events (read-only)
    audit_rows = (
        db.query(AuditLog)
        .filter(or_(AuditLog.request_id == request_id, AuditLog.entity_id == request_id))
        .order_by(AuditLog.id.asc())
        .all()
    )
    payload["audit_trail"] = [
        {
            "event_id": a.event_id,
            "sequence_no": a.sequence_no,
            "action": a.action,
            "result": a.result,
            "actor_username": a.actor_username or a.actor_id,
            "actor_role": a.actor_role,
            "before_state": a.before_state,
            "after_state": a.after_state,
            "details": a.details,
            "event_hash": a.event_hash,
            "timestamp": ensure_utc(a.timestamp).isoformat() if a.timestamp else None,
        }
        for a in audit_rows
    ]
    return payload


@router.get("/api/v1/cases/{request_id}/documents/{document_id}/content")
def stream_case_document(
    request_id: str,
    document_id: int,
    preview: bool = Query(False),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
):
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    check_case_access(user, screening, write=False)

    doc = (
        db.query(CaseDocument)
        .filter(CaseDocument.id == document_id, CaseDocument.screening_id == screening.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    rel = doc.preview_storage_path if (preview and doc.preview_storage_path) else doc.storage_path
    media_type = "image/png" if (preview and doc.preview_storage_path) else doc.mime_type

    try:
        content = secure_storage.read_bytes(rel)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Stored document artifact is missing on disk.")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to read stored document: {exc}") from exc

    create_audit_event(
        db,
        action="DOCUMENT_VIEWED",
        result="SUCCESS",
        request_id=request_id,
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="document",
        entity_id=str(doc.id),
        document_hash=doc.sha256_hash,
        details=f"role={doc.doc_role};preview={preview}",
    )
    db.commit()

    return StreamingResponse(
        io.BytesIO(content),
        media_type=media_type,
        headers={
            "Content-Disposition": f'inline; filename="{sanitize_filename(doc.original_filename)}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.post("/api/v1/cases/{request_id}/evidence")
async def upload_case_evidence(
    request_id: str,
    file: UploadFile = File(...),
    note: str | None = Form(None),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("upload_evidence")),
):
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    if user.role == Role.AUDITOR:
        raise HTTPException(status_code=403, detail="Auditors have read-only access.")
    if not file.filename or not allowed_file(file.filename, evidence=True):
        raise HTTPException(status_code=400, detail="Unsupported evidence file type.")

    try:
        data = await read_upload_bytes(file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    ok, mime, err = verify_magic_bytes(data, file.filename, evidence=True)
    if not ok:
        raise HTTPException(status_code=400, detail=err)

    suffix = Path(file.filename).suffix.lower() or ".bin"
    rel, is_enc, sha = secure_storage.save_bytes(data, request_id=request_id, suffix=suffix, subdir="evidence")

    doc = CaseDocument(
        screening_id=screening.id,
        doc_role="evidence",
        original_filename=sanitize_filename(file.filename),
        mime_type=mime,
        file_size_bytes=len(data),
        sha256_hash=sha,
        storage_path=rel,
        is_encrypted=is_enc,
        uploaded_by_user_id=user.id,
    )
    db.add(doc)
    db.flush()

    ev = create_audit_event(
        db,
        action="EVIDENCE_ATTACHED",
        result="SUCCESS",
        request_id=request_id,
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="document",
        entity_id=str(doc.id),
        document_hash=sha,
        details=f"filename={doc.original_filename};note={(note or '')[:200]}",
    )

    db.add(
        CaseDecision(
            screening_id=screening.id,
            decision_type="NOTE",
            previous_status=screening.case_status,
            new_status=screening.case_status,
            ai_classification_at_time=screening.classification,
            ai_risk_score_at_time=screening.risk_score,
            is_override=False,
            justification=note.strip() if note and note.strip() else f"Evidence attachment added: {doc.original_filename}",
            evidence_refs=[f"document:{doc.id}", f"sha256:{sha[:16]}"],
            actor_user_id=user.id,
            actor_name=user.name,
            actor_role=user.role.value,
            audit_event_id=ev.event_id,
        )
    )
    db.commit()
    return {"id": doc.id, "original_filename": doc.original_filename, "sha256_hash": sha, "is_encrypted": is_enc}


@router.post("/api/v1/cases/{request_id}/decisions")
def record_case_decision(
    request_id: str,
    body: CaseDecisionRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("review")),
):
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    check_case_access(user, screening, write=True)

    new_status = body.status.strip().upper().replace(" ", "_")
    if new_status not in ALLOWED_CASE_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid decision status. Allowed: {sorted(ALLOWED_CASE_STATUSES)}")

    justification = (body.justification or "").strip()
    if new_status in {"REJECTED", "ESCALATED", "FURTHER_VERIFICATION_REQUIRED", "UNABLE_TO_DETERMINE"} and len(justification) < 10:
        raise HTTPException(
            status_code=400,
            detail=f"A documented justification (at least 10 characters) is required for '{new_status}'.",
        )

    # Detect override of AI baseline assessment
    ai_cls = screening.classification
    is_override = (
        (ai_cls == "HIGH_RISK" and new_status == "VERIFIED")
        or (ai_cls == "LOW_RISK" and new_status == "REJECTED")
    )
    sys_cfg = get_system_settings(db)
    if is_override and sys_cfg.get("require_justification_on_override", True) and len(justification) < 15:
        raise HTTPException(
            status_code=400,
            detail="Overriding the AI risk assessment requires a detailed justification (at least 15 characters).",
        )

    prev_status = screening.case_status
    now_dt = datetime.now(timezone.utc)
    screening.case_status = new_status
    screening.reviewed_by_user_id = user.id
    screening.reviewed_at = now_dt
    if new_status == "ESCALATED":
        screening.priority = "URGENT"

    # Sync eligible human ground truth to LearningSample (never overwrites history; flagged for validation!)
    sample = db.query(LearningSample).filter(LearningSample.screening_id == screening.id).order_by(LearningSample.id.desc()).first()
    if sample and new_status in {"VERIFIED", "REJECTED", "FURTHER_VERIFICATION_REQUIRED", "ESCALATED"}:
        label_map = {
            "VERIFIED": "VERIFIED",
            "REJECTED": "HIGH_RISK",
            "ESCALATED": "REVIEW_REQUIRED",
            "FURTHER_VERIFICATION_REQUIRED": "REVIEW_REQUIRED",
        }
        sample.reviewer_label = label_map[new_status]
        sample.reviewer_id = user.id
        sample.reviewer_notes = justification or None
        sample.is_reviewed = True
        sample.is_training_eligible = new_status in {"VERIFIED", "REJECTED"}
        sample.reviewed_at = now_dt

    ev = create_audit_event(
        db,
        action="CASE_DECISION_RECORDED",
        result=new_status,
        request_id=request_id,
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="case",
        entity_id=request_id,
        document_hash=screening.document_hash,
        before_state={"case_status": prev_status},
        after_state={"case_status": new_status, "is_override": is_override},
        details=f"ai_classification={ai_cls};override={is_override};justification={justification[:300]}",
    )

    decision = CaseDecision(
        screening_id=screening.id,
        decision_type="HUMAN_REVIEW",
        previous_status=prev_status,
        new_status=new_status,
        ai_classification_at_time=ai_cls,
        ai_risk_score_at_time=screening.risk_score,
        is_override=is_override,
        justification=justification or f"Case marked as {new_status}.",
        evidence_refs=body.evidence_refs or [],
        actor_user_id=user.id,
        actor_name=user.name,
        actor_role=user.role.value,
        audit_event_id=ev.event_id,
    )
    db.add(decision)

    if new_status == "ESCALATED":
        create_notification(
            db,
            recipient_role="Administrator",
            title=f"Case escalated: {request_id[:8]}",
            message=f"{user.name} escalated case {request_id[:8]}. Reason: {justification[:140]}",
            severity="high",
            case_request_id=request_id,
        )

    db.commit()
    return {
        "message": f"Decision '{new_status}' recorded in immutable history.",
        "request_id": request_id,
        "previous_status": prev_status,
        "new_status": new_status,
        "is_override": is_override,
        "audit_event_id": ev.event_id,
        "decision_id": decision.id,
    }


@router.post("/api/v1/cases/{request_id}/notes")
def add_case_note(
    request_id: str,
    body: CaseNoteRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
):
    if user.role == Role.AUDITOR:
        raise HTTPException(status_code=403, detail="Auditor role has read-only access.")
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    ev = create_audit_event(
        db,
        action="CASE_NOTE_ADDED",
        result="SUCCESS",
        request_id=request_id,
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="case",
        entity_id=request_id,
        details=body.note.strip()[:400],
    )
    db.add(
        CaseDecision(
            screening_id=screening.id,
            decision_type="NOTE",
            previous_status=screening.case_status,
            new_status=screening.case_status,
            ai_classification_at_time=screening.classification,
            ai_risk_score_at_time=screening.risk_score,
            is_override=False,
            justification=body.note.strip(),
            actor_user_id=user.id,
            actor_name=user.name,
            actor_role=user.role.value,
            audit_event_id=ev.event_id,
        )
    )
    db.commit()
    return {"message": "Note added.", "audit_event_id": ev.event_id}


ALLOWED_EDITABLE_FIELDS = {
    "name",
    "father_name",
    "date_of_birth",
    "gender",
    "document_number",
    "aadhaar_number",
    "pan_number",
    "passport_number",
    "voter_id_number",
    "dl_number",
    "issue_date",
    "expiry_date",
    "address",
    "pin_code",
    "nationality",
}

_SENSITIVE_FIELD_KEYS = {
    "document_number",
    "aadhaar_number",
    "pan_number",
    "passport_number",
    "voter_id_number",
    "dl_number",
}


@router.patch("/api/v1/cases/{request_id}/fields")
def correct_case_extracted_fields(
    request_id: str,
    body: CaseFieldsUpdateRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("review")),
):
    """Allow authorized Reviewers/Administrators to correct extracted OCR fields with audit logging."""
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    check_case_access(user, screening, write=True)

    reason = (body.reason or "").strip()
    if len(reason) < 5:
        raise HTTPException(status_code=400, detail="A brief reason (at least 5 characters) is required to correct extracted fields.")

    clean_updates = {
        k: (str(v).strip() if v is not None else None)
        for k, v in (body.fields or {}).items()
        if k in ALLOWED_EDITABLE_FIELDS
    }
    if not clean_updates:
        raise HTTPException(status_code=400, detail="No editable extracted fields provided.")

    extracted = dict(screening.extracted_fields or {})
    conf_map = dict(screening.field_confidences or {})
    before_audit: dict[str, Any] = {}
    after_audit: dict[str, Any] = {}
    now_iso = datetime.now(timezone.utc).isoformat()
    changed_keys: list[str] = []

    for k, new_val in clean_updates.items():
        old_val = extracted.get(k)
        if old_val == new_val:
            continue
        changed_keys.append(k)
        before_audit[k] = mask_document_number(str(old_val), screening.document_type) if (old_val and k in _SENSITIVE_FIELD_KEYS) else old_val
        after_audit[k] = mask_document_number(str(new_val), screening.document_type) if (new_val and k in _SENSITIVE_FIELD_KEYS) else new_val
        extracted[k] = new_val
        conf_map[k] = {
            "confidence": None,
            "confidence_pct": None,
            "level": "MANUAL",
            "status": "MANUAL_CORRECTION",
            "source": "reviewer_correction",
            "corrected_by": user.username,
            "corrected_at": now_iso,
            "reason": reason[:200],
            "box": None,
            "source_line": None,
        }

    if not changed_keys:
        return {"message": "No field values changed.", "request_id": request_id, "changed_fields": []}

    screening.extracted_fields = extracted
    screening.field_confidences = conf_map
    if "name" in clean_updates and clean_updates["name"]:
        screening.applicant_name = clean_updates["name"]
    if "date_of_birth" in clean_updates and clean_updates["date_of_birth"]:
        screening.applicant_dob = clean_updates["date_of_birth"]
    if "document_number" in clean_updates and clean_updates["document_number"]:
        screening.applicant_id_number_masked = mask_document_number(clean_updates["document_number"], screening.document_type)

    ev = create_audit_event(
        db,
        action="CASE_FIELDS_CORRECTED",
        result="SUCCESS",
        request_id=request_id,
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="case_fields",
        entity_id=request_id,
        before_state=before_audit,
        after_state=after_audit,
        details=f"fields={','.join(changed_keys)};reason={reason[:250]}",
    )

    db.add(
        CaseDecision(
            screening_id=screening.id,
            decision_type="NOTE",
            previous_status=screening.case_status,
            new_status=screening.case_status,
            ai_classification_at_time=screening.classification,
            ai_risk_score_at_time=screening.risk_score,
            is_override=False,
            justification=f"Corrected extracted field(s) ({', '.join(changed_keys)}): {reason}",
            evidence_refs=[f"fields:{','.join(changed_keys)}"],
            actor_user_id=user.id,
            actor_name=user.name,
            actor_role=user.role.value,
            audit_event_id=ev.event_id,
        )
    )
    db.commit()
    return {
        "message": f"Updated {len(changed_keys)} field(s) with audit log.",
        "request_id": request_id,
        "changed_fields": changed_keys,
        "audit_event_id": ev.event_id,
    }


@router.post("/api/v1/cases/{request_id}/verify-source")
def recheck_authorized_source(
    request_id: str,
    body: CaseVerifySourceRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("review")),
):
    """Trigger an authorized-source (DigiLocker) verification check for an existing case."""
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    check_case_access(user, screening, write=True)

    extracted = screening.extracted_fields or {}
    doc_num = (
        extracted.get("document_number")
        or extracted.get("aadhaar_number")
        or extracted.get("pan_number")
        or extracted.get("passport_number")
        or extracted.get("dl_number")
    )
    result = authorized_source_service.verify_document(
        document_type=screening.document_type,
        document_number=doc_num,
        name=extracted.get("name") or screening.applicant_name,
        dob=extracted.get("date_of_birth") or screening.applicant_dob,
        consent_token=body.consent_token,
    )

    screening.authorized_source_data = result
    db.add(
        IntegrationLog(
            provider=result.get("provider", "DigiLocker"),
            request_id=request_id,
            status=result.get("status", "UNKNOWN"),
            reference_id=result.get("reference"),
            response_code=result.get("response_code"),
            latency_ms=result.get("latency_ms"),
            message=result.get("message"),
        )
    )
    ev = create_audit_event(
        db,
        action="AUTHORIZED_SOURCE_CHECKED",
        result=str(result.get("status", "UNKNOWN")),
        request_id=request_id,
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="authorized_source",
        entity_id=request_id,
        details=f"provider={result.get('provider')};verified={result.get('verified')};status={result.get('status')}",
    )
    db.commit()
    return {"request_id": request_id, "authorized_source": result, "audit_event_id": ev.event_id}


@router.patch("/api/v1/cases/{request_id}/priority")
def update_case_priority(
    request_id: str,
    body: CasePriorityRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("review")),
):
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    prio = body.priority.strip().upper()
    if prio not in ALLOWED_PRIORITIES:
        raise HTTPException(status_code=400, detail=f"Invalid priority. Allowed: {sorted(ALLOWED_PRIORITIES)}")
    prev = screening.priority
    screening.priority = prio
    create_audit_event(
        db,
        action="CASE_PRIORITY_UPDATED",
        result="SUCCESS",
        request_id=request_id,
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="case",
        entity_id=request_id,
        before_state={"priority": prev},
        after_state={"priority": prio},
        details=body.reason,
    )
    db.commit()
    return {"request_id": request_id, "previous_priority": prev, "priority": prio}


@router.patch("/api/v1/cases/{request_id}/assign")
def assign_case_reviewer(
    request_id: str,
    body: CaseAssignRequest,
    db: Session = Depends(get_db),
    admin: AuthenticatedUser = Depends(require_permission("assign_cases")),
):
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    prev_id = screening.assigned_reviewer_id
    target_user = None
    if body.reviewer_user_id is not None:
        target_user = db.query(User).filter(User.id == body.reviewer_user_id, User.is_active.is_(True)).first()
        if not target_user:
            raise HTTPException(status_code=404, detail="Assigned reviewer not found or inactive.")
        if target_user.role not in {Role.REVIEWER.value, Role.ADMINISTRATOR.value}:
            raise HTTPException(status_code=400, detail="Cases can only be assigned to Reviewer or Administrator accounts.")

    screening.assigned_reviewer_id = target_user.id if target_user else None
    ev = create_audit_event(
        db,
        action="CASE_ASSIGNED",
        result="SUCCESS",
        request_id=request_id,
        actor_id=str(admin.id),
        actor_username=admin.username,
        actor_role=admin.role.value,
        ip_address=admin.ip_address,
        entity_type="case",
        entity_id=request_id,
        before_state={"assigned_reviewer_id": prev_id},
        after_state={"assigned_reviewer_id": screening.assigned_reviewer_id},
        details=body.note,
    )
    if target_user:
        create_notification(
            db,
            recipient_user_id=target_user.id,
            title=f"Case assigned: {request_id[:8]}",
            message=f"{admin.name} assigned case {request_id[:8]} ({screening.document_type}) to you.",
            severity="info",
            case_request_id=request_id,
        )
    db.commit()
    return {"request_id": request_id, "assigned_reviewer_id": screening.assigned_reviewer_id, "audit_event_id": ev.event_id}


@router.get("/api/v1/cases/{request_id}/report.pdf")
def download_case_report_pdf(
    request_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("export_reports")),
):
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    check_case_access(user, screening, write=False)

    sys_cfg = get_system_settings(db)
    mask_pii = bool(sys_cfg.get("anonymize_exports", True)) or not user.has_permission("view_unmasked_pii")
    payload = serialize_case_detail(screening, db, user=user, mask_pii_override=mask_pii)
    pdf_bytes, media_type = generate_case_pdf_bytes(payload)
    ext = "pdf" if media_type == "application/pdf" else "html"

    create_audit_event(
        db,
        action="CASE_REPORT_GENERATED",
        result="SUCCESS",
        request_id=request_id,
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="report",
        entity_id=request_id,
        document_hash=screening.document_hash,
        details=f"format={ext};masked={mask_pii}",
    )
    db.commit()

    return Response(
        content=pdf_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="ShieldX_Report_{request_id[:12]}.{ext}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/api/v1/cases/{request_id}/report.html")
def preview_case_report_html(
    request_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("export_reports")),
):
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    check_case_access(user, screening, write=False)
    sys_cfg = get_system_settings(db)
    mask_pii = bool(sys_cfg.get("anonymize_exports", True)) or not user.has_permission("view_unmasked_pii")
    payload = serialize_case_detail(screening, db, user=user, mask_pii_override=mask_pii)
    return Response(content=generate_case_html_report(payload), media_type="text/html")


@router.post("/api/v1/cases/{request_id}/anonymize")
def anonymize_case_pii(
    request_id: str,
    db: Session = Depends(get_db),
    admin: AuthenticatedUser = Depends(require_permission("anonymize_data")),
):
    screening = db.query(Screening).filter(Screening.request_id == request_id).first()
    if not screening:
        raise HTTPException(status_code=404, detail="Case not found.")
    if screening.is_anonymized:
        raise HTTPException(status_code=400, detail="Case data is already anonymized.")

    # Delete stored document binaries while preserving hash fingerprint & audit trail
    deleted_files = 0
    for doc in list(screening.documents):
        if secure_storage.delete(doc.storage_path):
            deleted_files += 1
        if doc.preview_storage_path:
            secure_storage.delete(doc.preview_storage_path)

    screening.applicant_name = "ANONYMIZED"
    screening.applicant_dob = "XXXX-XX-XX"
    screening.applicant_id_number_masked = "XXXXXXXX"
    screening.applicant_address = "ANONYMIZED"
    screening.raw_text = ""
    screening.extracted_fields = {}
    screening.verification_data = {}
    screening.is_anonymized = True

    create_audit_event(
        db,
        action="CASE_PII_ANONYMIZED",
        result="SUCCESS",
        request_id=request_id,
        actor_id=str(admin.id),
        actor_username=admin.username,
        actor_role=admin.role.value,
        ip_address=admin.ip_address,
        entity_type="case",
        entity_id=request_id,
        document_hash=screening.document_hash,
        details=f"Right-to-erasure anonymization completed. deleted_files={deleted_files}",
    )
    db.commit()
    return {"message": "Case PII anonymized and stored files purged.", "request_id": request_id, "deleted_files": deleted_files}


# ---------------------------------------------------------------------------
# Saved Case Filter Views
# ---------------------------------------------------------------------------

@router.get("/api/v1/saved-views")
def list_saved_views(
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
    db: Session = Depends(get_db),
):
    rows = db.query(SavedView).filter(SavedView.user_id == user.id).order_by(SavedView.created_at.desc()).all()
    return [{"id": r.id, "name": r.name, "filters": r.filters_json} for r in rows]


@router.post("/api/v1/saved-views", status_code=201)
def create_saved_view(
    body: SavedViewCreateRequest,
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
    db: Session = Depends(get_db),
):
    sv = SavedView(user_id=user.id, name=body.name.strip(), filters_json=body.filters)
    db.add(sv)
    db.commit()
    db.refresh(sv)
    return {"id": sv.id, "name": sv.name, "filters": sv.filters_json}


@router.delete("/api/v1/saved-views/{view_id}")
def delete_saved_view(
    view_id: int,
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
    db: Session = Depends(get_db),
):
    sv = db.query(SavedView).filter(SavedView.id == view_id, SavedView.user_id == user.id).first()
    if not sv:
        raise HTTPException(status_code=404, detail="Saved view not found.")
    db.delete(sv)
    db.commit()
    return {"message": "Saved view deleted."}
