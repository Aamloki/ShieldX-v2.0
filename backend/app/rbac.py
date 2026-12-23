from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .core.logging_config import actor_ctx
from .core.security import decode_access_token
from .database import get_db
from .models import Screening, User, UserSession, ensure_utc

security = HTTPBearer(auto_error=False)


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
        "audit": False,  # Can view audit trail of individual reviewed cases, not full system audit logs
        "verify_audit": False,
        "manage_users": False,
        "manage_models": False,
        "manage_settings": False,
        "anonymize_data": False,
    },
    Role.AUDITOR: {
        "screen": False,
        "view_cases": True,
        "view_unmasked_pii": False,  # Privacy safeguard: auditors see masked PII by default
        "review": False,  # Strictly read-only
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
        if user_id_raw is None or not role_value:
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

    # Check server-side session revocation when jti is present
    if jti:
        session = db.query(UserSession).filter(UserSession.jti == jti).first()
        if session:
            now_dt = datetime.now(timezone.utc)
            if session.revoked_at is not None:
                raise HTTPException(status_code=401, detail="Session has been revoked. Please sign in again.")
            exp = ensure_utc(session.expires_at)
            if exp and exp < now_dt:
                raise HTTPException(status_code=401, detail="Session has expired. Please sign in again.")
            session.last_seen_at = now_dt
            db.flush()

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
        # If case is explicitly assigned to a different reviewer, block unauthorized override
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

    # Read access: Analysts can see cases they created or unassigned/team cases (standard operational queue)
    # Reviewers can see assigned cases and pending unassigned queue (and historical cases).
    # Administrators and Auditors can see all cases (Auditors receive masked PII).
    if user.role in {Role.ADMINISTRATOR, Role.AUDITOR, Role.REVIEWER, Role.ANALYST}:
        return

    raise HTTPException(status_code=403, detail="Not authorized to access this case.")


def permissions_matrix_payload() -> dict[str, dict[str, bool]]:
    return {
        role.value: perms
        for role, perms in ROLE_PERMISSIONS.items()
        if role != Role.SYSTEM
    }
