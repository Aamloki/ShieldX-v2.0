from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, text
from sqlalchemy.orm import Session

from ..audit_service import create_audit_event
from ..core.config import settings
from ..core.rate_limit import rate_limiter
from ..core.security import password_hash_algorithm
from ..core.storage import secure_storage
from ..database import get_db
from ..models import IntegrationLog, Notification, Screening, SystemSetting, ensure_utc
from ..rbac import AuthenticatedUser, get_current_user, require_permission
from ..schemas.schemas import SettingsUpdateRequest
from ..services.authorized_source_service import authorized_source_service
from ..services.face_service import get_face_provider_capabilities
from ..services.ocr_service import get_ocr_capabilities
from ..services.preprocess import get_pdf_backend_status
from ..services.report_service import REPORTLAB_AVAILABLE
from .serializers import DEFAULT_SYSTEM_SETTINGS, get_system_settings

router = APIRouter(tags=["System, Health, Settings & Notifications"])


@router.get("/health")
@router.get("/api/v1/health")
def health(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "shieldx-api",
        "version": settings.app_version,
        "environment": settings.env,
        "database": "connected" if db_ok else "error",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/api/v1/system/public-info")
def public_info():
    """Minimal non-sensitive metadata for login page environment banner."""
    payload: dict = {
        "app_name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.env,
        "is_demo": settings.is_demo,
    }
    # Never expose demo account hints or credentials in production!
    if not settings.is_production and settings.allow_demo_seed and settings.env in {"demo", "development"}:
        payload["demo_accounts_hint"] = [
            {"role": "Administrator", "username": "admin"},
            {"role": "Analyst", "username": "analyst"},
            {"role": "Reviewer", "username": "reviewer"},
            {"role": "Auditor", "username": "auditor"},
        ]
    return payload


@router.get("/api/v1/system/capabilities")
def system_capabilities(
    user: AuthenticatedUser = Depends(get_current_user),
):
    ocr_cap = get_ocr_capabilities()
    face_cap = get_face_provider_capabilities()
    pdf_cap = get_pdf_backend_status()
    storage_status = secure_storage.status
    rl_status = rate_limiter.status

    capabilities = [
        {"name": "Authentication, RBAC & Session Revocation", "status": "IMPLEMENTED", "detail": f"4 roles · Server-side idle timeout ({settings.session_idle_minutes}m default) · Password hashing: {password_hash_algorithm()}"},
        {"name": "Shared Rate Limiting & Auth Throttling", "status": "IMPLEMENTED" if rl_status["shared"] else "LIMITED", "detail": f"Backend={rl_status['backend']}, shared={rl_status['shared']}, fail_closed={rl_status['fail_closed']}"},
        {"name": "SHA-256 Hash-Linked Audit & Integrity Verification", "status": "IMPLEMENTED" if settings.external_audit_anchor_configured else "LIMITED", "detail": f"Tamper-evident hash-linked chain with backup anchors (NOT tamper-proof without external WORM storage); HMAC signing={'ON' if settings.audit_hmac_configured else 'OFF'}; external anchoring={'CONFIGURED' if settings.external_audit_anchor_configured else 'UNAVAILABLE'}"},
        {"name": "Document Quality Assessment & Duplicate Detection", "status": "IMPLEMENTED", "detail": "Sharpness, exposure, contrast, glare, skew + exact SHA-256 & perceptual dHash checks"},
        {"name": "Cross-Document Comparison Engine", "status": "IMPLEMENTED", "detail": "Distinguishes exact/fuzzy match, OCR extraction uncertainty, genuine contradiction, and unavailable fields"},
        {"name": "Evidence-Based Explainable Risk Engine", "status": "IMPLEMENTED", "detail": "Explicit INSUFFICIENT_EVIDENCE state; missing/unavailable services are never scored as fraud"},
        {"name": "Immutable Case Review Workspace & Override History", "status": "IMPLEMENTED", "detail": "Preserves baseline AI assessment, reviewer justifications, overrides, and audit links"},
        {"name": "PDF Case Report Generator", "status": "IMPLEMENTED" if REPORTLAB_AVAILABLE else "LIMITED", "detail": "ReportLab government-grade PDF export" if REPORTLAB_AVAILABLE else "HTML printable fallback (install reportlab for native PDF)"},
        {"name": "PDF Page Rendering", "status": "IMPLEMENTED" if pdf_cap["available"] else "UNAVAILABLE", "detail": f"Active backends: {', '.join(pdf_cap['backends'])}" if pdf_cap["backends"] else "Install pypdfium2, PyMuPDF, or Poppler + pdf2image"},
        {"name": "Multilingual OCR (English + Indian Scripts)", "status": "IMPLEMENTED" if (ocr_cap["paddle_ocr_installed"] or ocr_cap["tesseract_available"] or ocr_cap["sarvam_configured"]) else "UNAVAILABLE", "detail": f"PaddleOCR={ocr_cap['paddle_ocr_installed']}, Tesseract={ocr_cap['tesseract_available']}, Sarvam={ocr_cap['sarvam_configured']}"},
        {"name": "Encryption at Rest", "status": "IMPLEMENTED" if storage_status["encryption_at_rest"] else "UNAVAILABLE", "detail": storage_status["message"]},
        {"name": "Face Matching & Passive Liveness", "status": "IMPLEMENTED" if (face_cap["insightface_installed"] or face_cap["deepface_installed"]) else "HEURISTIC_ONLY", "detail": "Validated embedding model active" if (face_cap["insightface_installed"] or face_cap["deepface_installed"]) else "Basic OpenCV Haar+SSIM / passive texture heuristic only (NOT certified PAD or ArcFace)"},
        {"name": "DigiLocker Authorized-Source Verification", "status": "IMPLEMENTED" if settings.digilocker_configured else "NOT_CONFIGURED", "detail": "Credentials configured for live authenticated checks" if settings.digilocker_configured else "Set DIGILOCKER_CLIENT_ID, DIGILOCKER_CLIENT_SECRET, and DIGILOCKER_API_BASE to enable"},
        {"name": "NSDL PAN / Parivahan DL / ECI EPIC APIs", "status": "PLANNED", "detail": "Adapter stubs ready; requires official government agency onboarding and credentials"},
        {"name": "ML Training Governance & Drift Monitoring", "status": "IMPLEMENTED", "detail": "Leakage-free raw features, class balancing, dataset versioning, confusion matrix, rollback & z-shift drift monitor"},
    ]

    return {
        "environment": settings.env,
        "version": settings.app_version,
        "storage": storage_status,
        "rate_limit": rl_status,
        "ocr": ocr_cap,
        "face": face_cap,
        "pdf": pdf_cap,
        "integrations": authorized_source_service.integration_statuses(),
        "capabilities": capabilities,
    }


@router.get("/api/v1/settings")
def read_settings(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
):
    return {
        "settings": get_system_settings(db),
        "storage_status": secure_storage.status,
        "https_required": settings.require_https,
        "environment": settings.env,
        "can_edit": user.has_permission("manage_settings"),
    }


@router.patch("/api/v1/settings")
def update_settings(
    body: SettingsUpdateRequest,
    db: Session = Depends(get_db),
    admin: AuthenticatedUser = Depends(require_permission("manage_settings")),
):
    allowed_keys = set(DEFAULT_SYSTEM_SETTINGS.keys())
    before = get_system_settings(db)
    updated_keys = {}
    for k, v in body.settings.items():
        if k not in allowed_keys:
            continue
        if k == "retention_days":
            v = max(30, min(3650, int(v)))
        elif k == "session_timeout_minutes":
            v = max(5, min(480, int(v)))
        else:
            v = bool(v)

        row = db.query(SystemSetting).filter(SystemSetting.key == k).first()
        if row:
            row.value_json = v
            row.updated_by = admin.username
        else:
            db.add(SystemSetting(key=k, value_json=v, updated_by=admin.username))
        updated_keys[k] = v

    create_audit_event(
        db,
        action="SYSTEM_SETTINGS_UPDATED",
        result="SUCCESS",
        actor_id=str(admin.id),
        actor_username=admin.username,
        actor_role=admin.role.value,
        ip_address=admin.ip_address,
        entity_type="settings",
        before_state={k: before.get(k) for k in updated_keys},
        after_state=updated_keys,
    )
    db.commit()
    return {"message": "Settings saved.", "settings": get_system_settings(db)}


@router.get("/api/v1/integrations/status")
def integration_status(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
):
    logs = db.query(IntegrationLog).order_by(IntegrationLog.created_at.desc()).limit(25).all()
    return {
        "integrations": authorized_source_service.integration_statuses(),
        "recent_logs": [
            {
                "id": l.id,
                "provider": l.provider,
                "request_id": l.request_id,
                "status": l.status,
                "reference_id": l.reference_id,
                "response_code": l.response_code,
                "latency_ms": l.latency_ms,
                "message": l.message,
                "created_at": ensure_utc(l.created_at).isoformat() if l.created_at else None,
            }
            for l in logs
        ],
    }


@router.get("/api/v1/notifications")
def list_notifications(
    unread_only: bool = False,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    q = db.query(Notification).filter(
        or_(
            Notification.recipient_user_id == user.id,
            Notification.recipient_role == user.role.value,
            (Notification.recipient_user_id.is_(None) & Notification.recipient_role.is_(None)),
        )
    )
    if unread_only:
        q = q.filter(Notification.is_read.is_(False))
    rows = q.order_by(Notification.created_at.desc()).limit(30).all()
    unread_count = sum(1 for r in rows if not r.is_read)
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": r.id,
                "title": r.title,
                "message": r.message,
                "severity": r.severity,
                "case_request_id": r.case_request_id,
                "is_read": bool(r.is_read),
                "created_at": ensure_utc(r.created_at).isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.post("/api/v1/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"id": notif.id, "is_read": True}


@router.post("/api/v1/notifications/read-all")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    db.query(Notification).filter(
        Notification.is_read.is_(False),
        or_(
            Notification.recipient_user_id == user.id,
            Notification.recipient_role == user.role.value,
        ),
    ).update({"is_read": True})
    db.commit()
    return {"message": "All notifications marked as read."}


@router.get("/api/v1/privacy/retention-preview")
def retention_preview(
    db: Session = Depends(get_db),
    admin: AuthenticatedUser = Depends(require_permission("manage_settings")),
):
    now_dt = datetime.now(timezone.utc)
    expired = (
        db.query(Screening)
        .filter(Screening.retention_expires_at.isnot(None), Screening.retention_expires_at <= now_dt, Screening.is_anonymized.is_(False))
        .count()
    )
    return {"expired_unpurged_cases": expired, "checked_at": now_dt.isoformat()}
