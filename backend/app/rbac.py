from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .core.config import settings
from .core.logging_config import actor_ctx
from .core.security import decode_access_token
from .database import get_db
from .models import Screening, SystemSetting, User, UserSession, ensure_utc

security = HTTPBearer(auto_error=False)

# Passive / polling endpoints must NOT extend an otherwise idle session.
# They STILL verify that the session has not expired, idled out, or been revoked.
PASSIVE_ACTIVITY_PATHS = {
    "/api/v1/health",
    "/health",
    "/api/v1/notifications",
    "/api/v1/auth/sessions",
    "/api/v1/dashboard/stats",
    "/api/v1/analytics/operational",
    "/api/v1/audit/verify",
}


class Role(str, Enum):
    ADMINISTRATOR = "Administrator"
    ANALYST = "Analyst"
    REVIEWER = "Reviewer"
    AUDITOR = "Auditor"
    SYSTEM = "SYSTEM"


# Granular RBAC matrix — single source of truth shared with frontend via /api/v1/auth/me
ROLE_PERMISSIONS: dict[Role, dict[str, bool]] = {
    Role.ADMINISTRATOR: {
        "screen": True,
        "view_cases": True,
        "view_unmasked_pii": True,
        "review": True,
        "assign_cases": True,
        "upload_evidence": True,
        "export_reports": True,
        "view_analytics": True,
        "audit": True,
        "verify_audit": True,
        "manage_users": True,
        "manage_models": True,
        "manage_settings": True,
        "anonymize_data": True,
    },
    Role.ANALYST: {
        "screen": True,
        "view_cases": True,
        "view_unmasked_pii": True,
        "review": False,
        "assign_cases": False,
        "upload_evidence": True,
        "export_reports": True,
        "view_analytics": True,
        "audit": False,
        "verify_audit": False,
        "manage_users": False,
        "manage_models": False,
        "manage_settings": False,
        "anonymize_data": False,
    },
    Role.REVIEWER: {
        "screen": False,
        "view_cases": True,
        "view_unmasked_pii": True,
        "review": True,
        "assign_cases": False,
        "upload_evidence": True,
        "export_reports": True,
        "view_analytics": True,
        "audit": False,
        "verify_audit": False,
        "manage_users": False,
        "manage_models": False,
        "manage_settings": False,
        "anonymize_data": False,
    },
    Role.AUDITOR: {
        "screen": False,
        "view_cases": True,
        "view_unmasked_pii": False,
        "review": False,
        "assign_cases": False,
        "upload_evidence": False,
        "export_reports": True,
        "view_analytics": True,
        "audit": True,
        "verify_audit": True,
        "manage_users": False,
        "manage_models": False,
        "manage_settings": False,
        "anonymize_data": False,
    },
    Role.SYSTEM: {
        "screen": True,
        "view_cases": True,
        "view_unmasked_pii": False,
        "review": False,
        "assign_cases": False,
        "upload_evidence": False,
        "export_reports": False,
        "view_analytics": False,
        "audit": True,
        "verify_audit": True,
        "manage_users": False,
        "manage_models": False,
        "manage_settings": False,
        "anonymize_data": False,
    },
}


@dataclass
class AuthenticatedUser:
    id: int
    username: str
    email: str
    name: str
    role: Role
    session_jti: str | None = None
    ip_address: str | None = None

    @property
    def permissions(self) -> dict[str, bool]:
        return dict(ROLE_PERMISSIONS.get(self.role, {}))

    def has_permission(self, permission: str) -> bool:
        return bool(ROLE_PERMISSIONS.get(self.role, {}).get(permission, False))


def get_client_ip(request: Request | None) -> str | None:
    if request is None:
        return None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host if request.client else None


def get_effective_idle_minutes(db: Session) -> int:
    """Resolve server-enforced idle session timeout (bounded 5..480 minutes)."""
    row = db.query(SystemSetting).filter(SystemSetting.key == "session_timeout_minutes").first()
    raw = row.value_json if row is not None and row.value_json is not None else settings.session_idle_minutes
    try:
        minutes = int(raw)
    except Exception:
        minutes = settings.session_idle_minutes
    return max(5, min(minutes, 480))


def _is_passive_request(request: Request) -> bool:
    """Identify background polling / refresh requests that must not reset idle timer."""
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        return False
    poll_hdr = (request.headers.get("x-background-poll") or "").strip().lower()
    if poll_hdr in {"1", "true", "yes"}:
        return True
    if request.url.path in PASSIVE_ACTIVITY_PATHS:
        return True
    return False


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Authentication required.")

    token = credentials.credentials
    try:
        payload = decode_access_token(token)
        user_id_raw = payload.get("sub")
        role_value = payload.get("role")
        jti = payload.get("jti")
        if user_id_raw is None or not role_value or not jti:
            raise HTTPException(status_code=401, detail="Invalid authentication token payload.")
        user_id = int(user_id_raw)
        token_role = Role(role_value)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")

    # Verify active user record in DB
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Account is inactive or does not exist.")

    # Strictly enforce server-side session record for EVERY role (including privileged roles)
    session = (
        db.query(UserSession)
        .filter(UserSession.jti == jti, UserSession.user_id == user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=401, detail="Session not found or invalidated. Please sign in again.")

    now_dt = datetime.now(timezone.utc)
    if session.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Session has been revoked. Please sign in again.")

    # 1. Absolute lifetime expiry check
    exp = ensure_utc(session.expires_at)
    if exp and exp < now_dt:
        session.revoked_at = now_dt
        session.revoked_reason = "absolute_expiry"
        db.commit()
        raise HTTPException(status_code=401, detail="Session has expired. Please sign in again.")

    # 2. Server-side idle timeout check (enforced equally across all roles)
    idle_minutes = get_effective_idle_minutes(db)
    last_seen = ensure_utc(session.last_seen_at) or ensure_utc(session.created_at) or now_dt
    if now_dt > (last_seen + timedelta(minutes=idle_minutes)):
        session.revoked_at = now_dt
        session.revoked_reason = "idle_timeout"
        db.commit()
        raise HTTPException(
            status_code=401,
            detail="Session expired due to inactivity. Please sign in again.",
        )

    # 3. Update last_seen_at ONLY on meaningful user activity (never on background polls)
    # Write mutations always persist activity; active GET reads update at most every 30s.
    if not _is_passive_request(request):
        is_write = request.method in {"POST", "PUT", "PATCH", "DELETE"}
        if is_write or (now_dt - last_seen).total_seconds() >= 30:
            session.last_seen_at = now_dt
            db.commit()

    effective_role = Role(user.role) if user.role in {r.value for r in Role} else token_role
    actor_ctx.set(f"{user.username}:{effective_role.value}")

    return AuthenticatedUser(
        id=user.id,
        username=user.username,
        email=user.email,
        name=user.name,
        role=effective_role,
        session_jti=jti,
        ip_address=get_client_ip(request),
    )


def get_current_role(user: AuthenticatedUser = Depends(get_current_user)) -> Role:
    return user.role


def get_current_user_id(user: AuthenticatedUser = Depends(get_current_user)) -> int:
    return user.id


def require_permission(permission: str):
    def dependency(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if not user.has_permission(permission):
            raise HTTPException(
                status_code=403,
                detail=f"Role '{user.role.value}' is not authorized for '{permission}' operations.",
            )
        return user

    return dependency


def require_roles(*allowed_roles: Role):
    def dependency(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Role '{user.role.value}' is not authorized for this resource.",
            )
        return user

    return dependency


def check_case_access(user: AuthenticatedUser, screening: Screening, *, write: bool = False) -> None:
    """Enforce case-level RBAC. Raises 403 when access is disallowed."""
    if not user.has_permission("view_cases"):
        raise HTTPException(status_code=403, detail="Not authorized to view cases.")

    if write:
        if user.role == Role.AUDITOR:
            raise HTTPException(status_code=403, detail="Auditor role has strictly read-only access.")
        if not user.has_permission("review"):
            raise HTTPException(
                status_code=403,
                detail=f"Role '{user.role.value}' cannot record case review decisions.",
            )
        if (
            user.role == Role.REVIEWER
            and screening.assigned_reviewer_id is not None
            and screening.assigned_reviewer_id != user.id
        ):
            raise HTTPException(
                status_code=403,
                detail="This case is assigned to another reviewer.",
            )
        return

    if user.role in {Role.ADMINISTRATOR, Role.AUDITOR, Role.REVIEWER, Role.ANALYST}:
        return

    raise HTTPException(status_code=403, detail="Not authorized to access this case.")


def permissions_matrix_payload() -> dict[str, dict[str, bool]]:
    return {
        role.value: perms
        for role, perms in ROLE_PERMISSIONS.items()
        if role != Role.SYSTEM
    }
