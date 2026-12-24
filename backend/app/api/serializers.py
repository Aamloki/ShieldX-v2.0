from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.privacy import mask_dob, mask_fields_dict, mask_generic
from ..models import Notification, Screening, SystemSetting, User, ensure_utc
from ..rbac import AuthenticatedUser

ALLOWED_CASE_STATUSES = {
    "PENDING_REVIEW",
    "VERIFIED",
    "FURTHER_VERIFICATION_REQUIRED",
    "ESCALATED",
    "REJECTED",
    "UNABLE_TO_DETERMINE",
}

ALLOWED_PRIORITIES = {"LOW", "NORMAL", "HIGH", "URGENT"}

DEFAULT_SYSTEM_SETTINGS: dict[str, Any] = {
    "retention_days": settings.default_retention_days,
    "anonymize_exports": True,
    "consent_required": True,
    "session_timeout_minutes": settings.session_idle_minutes,
    "mask_pii_for_auditors": True,
    "auto_escalate_high_risk": True,
    "require_justification_on_override": True,
}


def get_system_settings(db: Session) -> dict[str, Any]:
    merged = dict(DEFAULT_SYSTEM_SETTINGS)
    rows = db.query(SystemSetting).all()
    for r in rows:
        merged[r.key] = r.value_json
    return merged


def create_notification(
    db: Session,
    *,
    title: str,
    message: str,
    severity: str = "info",
    recipient_user_id: int | None = None,
    recipient_role: str | None = None,
    case_request_id: str | None = None,
) -> Notification:
    notif = Notification(
        recipient_user_id=recipient_user_id,
        recipient_role=recipient_role,
        title=title[:160],
        message=message,
        severity=severity,
        case_request_id=case_request_id,
    )
    db.add(notif)
    db.flush()
    return notif


def _user_name_map(db: Session, user_ids: set[int]) -> dict[int, str]:
    ids = {uid for uid in user_ids if uid}
    if not ids:
        return {}
    rows = db.query(User.id, User.name).filter(User.id.in_(ids)).all()
    return {r[0]: r[1] for r in rows}


def serialize_case_summary(
    s: Screening,
    *,
    user: AuthenticatedUser,
    user_names: dict[int, str] | None = None,
    mask_pii: bool = False,
) -> dict[str, Any]:
    names = user_names or {}
    should_mask = mask_pii or (not user.has_permission("view_unmasked_pii"))
    app_name = s.applicant_name or "Applicant"
    if should_mask and not s.is_anonymized and s.applicant_name:
        parts = s.applicant_name.split()
        app_name = " ".join(p[0] + "***" if len(p) > 1 else p for p in parts)

    return {
        "id": s.id,
        "request_id": s.request_id,
        "filename": s.filename,
        "document_type": s.document_type or "Identity Document",
        "risk_score": s.risk_score,
        "classification": s.classification,
        "evidence_coverage_pct": round(s.evidence_coverage * 100, 1) if s.evidence_coverage is not None else None,
        "case_status": s.case_status or "PENDING_REVIEW",
        "priority": s.priority or "NORMAL",
        "applicant_name": app_name,
        "applicant_dob": mask_dob(s.applicant_dob) if should_mask else s.applicant_dob,
        "applicant_id_number_masked": s.applicant_id_number_masked,
        "applicant_country": s.applicant_country,
        "ocr_confidence": s.ocr_confidence,
        "ocr_engine": s.ocr_engine,
        "quality_grade": s.quality_grade,
        "quality_score": s.quality_score,
        "face_similarity": s.face_similarity,
        "face_status": s.face_status,
        "anomaly_score": s.anomaly_score,
        "is_duplicate_flagged": bool(s.is_duplicate_flagged),
        "is_demo": bool(s.is_demo),
        "data_source": s.data_source or ("demo" if s.is_demo else "production"),
        "is_anonymized": bool(s.is_anonymized),
        "created_by_user_id": s.created_by_user_id,
        "analyst_name": names.get(s.created_by_user_id) if s.created_by_user_id else "ShieldX System",
        "assigned_reviewer_id": s.assigned_reviewer_id,
        "assigned_reviewer_name": names.get(s.assigned_reviewer_id) if s.assigned_reviewer_id else None,
        "reviewed_by_name": names.get(s.reviewed_by_user_id) if s.reviewed_by_user_id else None,
        "processing_ms": s.processing_ms,
        "created_at": ensure_utc(s.created_at).isoformat() if s.created_at else None,
        "reviewed_at": ensure_utc(s.reviewed_at).isoformat() if s.reviewed_at else None,
    }


def serialize_case_detail(
    s: Screening,
    db: Session,
    *,
    user: AuthenticatedUser,
    mask_pii_override: bool = False,
) -> dict[str, Any]:
    should_mask = mask_pii_override or (not user.has_permission("view_unmasked_pii"))
    uids = {x for x in (s.created_by_user_id, s.assigned_reviewer_id, s.reviewed_by_user_id) if x}
    user_names = _user_name_map(db, uids)
    summary = serialize_case_summary(s, user=user, user_names=user_names, mask_pii=should_mask)

    extracted = s.extracted_fields or {}
    if should_mask:
        extracted = mask_fields_dict(extracted, doc_type=s.document_type, mask_name=True)

    ver_data = s.verification_data or {}
    if should_mask:
        ver_data = mask_fields_dict(ver_data, doc_type=s.document_type, mask_name=True)

    raw_fc = s.field_confidences or {}
    if should_mask and raw_fc:
        field_confidences = {}
        for k, meta in raw_fc.items():
            if isinstance(meta, dict):
                mc = dict(meta)
                if mc.get("source_line"):
                    mc["source_line"] = "[MASKED FOR PRIVACY]"
                field_confidences[k] = mc
            else:
                field_confidences[k] = meta
    else:
        field_confidences = raw_fc

    documents = [
        {
            "id": d.id,
            "doc_role": d.doc_role,
            "original_filename": d.original_filename,
            "mime_type": d.mime_type,
            "file_size_bytes": d.file_size_bytes,
            "sha256_hash": d.sha256_hash,
            "perceptual_hash": d.perceptual_hash,
            "is_encrypted": bool(d.is_encrypted),
            "page_count": d.page_count,
            "has_preview": bool(d.preview_storage_path),
            "created_at": ensure_utc(d.created_at).isoformat() if d.created_at else None,
        }
        for d in sorted(s.documents, key=lambda x: x.created_at or 0)
    ]

    decisions = [
        {
            "id": dec.id,
            "decision_type": dec.decision_type,
            "previous_status": dec.previous_status,
            "new_status": dec.new_status,
            "ai_classification_at_time": dec.ai_classification_at_time,
            "ai_risk_score_at_time": dec.ai_risk_score_at_time,
            "is_override": bool(dec.is_override),
            "justification": dec.justification,
            "evidence_refs": dec.evidence_refs or [],
            "actor_name": dec.actor_name,
            "actor_role": dec.actor_role,
            "audit_event_id": dec.audit_event_id,
            "created_at": ensure_utc(dec.created_at).isoformat() if dec.created_at else None,
        }
        for dec in sorted(s.decisions, key=lambda x: x.id)
    ]

    risk_flags = [
        {
            "id": fl.id,
            "type": fl.flag_type,
            "factor_key": fl.factor_key,
            "severity": fl.severity,
            "confidence": fl.confidence,
            "evidence_ref": fl.evidence_ref,
            "description": fl.description,
        }
        for fl in s.flags
    ]

    return {
        **summary,
        "applicant_address": (
            mask_generic(s.applicant_address, keep_last=8)
            if (should_mask and s.applicant_address)
            else s.applicant_address
        ),
        "consent_recorded": bool(s.consent_recorded),
        "document_hash": s.document_hash,
        "perceptual_hash": s.perceptual_hash,
        "ocr_language": s.ocr_language,
        "duplicate_matches": s.duplicate_matches or [],
        "verification_data": ver_data,
        "extracted_fields": extracted,
        "field_confidences": field_confidences,
        "raw_text": "[MASKED FOR PRIVACY]" if (should_mask and not s.is_anonymized and s.raw_text) else (s.raw_text or ""),
        "document_quality": s.document_quality or {},
        "anomalies": s.anomalies_data or [],
        "cross_document": s.cross_document_data or {"performed": False, "classification": "Not Performed", "comparisons": []},
        "face_verification": s.face_data or {"performed": False, "status": "NOT_SUBMITTED", "similarity": s.face_similarity},
        "authorized_source": s.authorized_source_data or {"provider": "DigiLocker", "status": "NOT_CONFIGURED", "verified": False},
        "risk_assessment": s.risk_assessment_data or {},
        "ai_assessment_snapshot": s.ai_assessment_snapshot or {},
        "learned_model": s.learned_model_data or None,
        "risk_flags": risk_flags,
        "documents": documents,
        "decisions": decisions,
        "pii_masked": should_mask,
        "retention_expires_at": ensure_utc(s.retention_expires_at).isoformat() if s.retention_expires_at else None,
    }
