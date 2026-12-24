from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..audit_service import create_audit_event
from ..core.config import settings
from ..core.rate_limit import RateLimitBackendUnavailable, rate_limiter
from ..core.security import (
    create_access_token,
    generate_secure_token,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_password,
)
from ..database import get_db
from ..models import PasswordResetToken, User, UserSession, ensure_utc
from ..rbac import (
    AuthenticatedUser,
    Role,
    get_client_ip,
    get_current_user,
    get_effective_idle_minutes,
    permissions_matrix_payload,
    require_permission,
)
from ..schemas.schemas import (
    LoginRequest,
    LoginResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    UserCreateRequest,
    UserUpdateRequest,
)
from .serializers import get_system_settings

router = APIRouter(tags=["Authentication & Accounts"])


def _rl_check(key: str, limit: int, window_s: int) -> tuple[bool, int]:
    try:
        return rate_limiter.check(key, limit, window_s)
    except RateLimitBackendUnavailable:
        raise HTTPException(
            status_code=503,
            detail="Authentication rate-limiting service is temporarily unavailable. Please retry shortly.",
            headers={"Retry-After": "30"},
        )


@router.post("/api/v1/auth/login", response_model=LoginResponse)
def login(
    request: Request,
    credentials: LoginRequest,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request) or "unknown"
    username = credentials.username.strip()
    user_key = username.lower()

    # Combined source-aware + pair-aware + soft global account throttling
    # prevents brute-force without allowing a single IP to trivially lock out legitimate users.
    ok_ip, retry_ip = _rl_check(f"login:ip:{ip}", settings.login_rate_limit * 3, settings.login_rate_window_s)
    ok_pair, retry_p = _rl_check(f"login:pair:{ip}:{user_key}", settings.login_rate_limit, settings.login_rate_window_s)
    ok_acct, retry_a = _rl_check(f"login:user:{user_key}", settings.login_rate_limit * 4, settings.login_rate_window_s)
    if not ok_ip or not ok_pair or not ok_acct:
        retry = max(retry_ip, retry_p, retry_a)
        raise HTTPException(
            status_code=429,
            detail=f"Too many authentication attempts. Retry in {retry} seconds.",
            headers={"Retry-After": str(retry)},
        )

    user = db.query(User).filter(func.lower(User.username) == user_key).first()
    now_dt = datetime.now(timezone.utc)

    # Check source-specific cooldown or hard account lock (return uniform 429 w/ Retry-After
    # to avoid confirming whether an account exists while recording the real audit event).
    if user and user.locked_until:
        lock_end = ensure_utc(user.locked_until)
        if lock_end and lock_end > now_dt:
            retry_s = max(1, int((lock_end - now_dt).total_seconds()))
            create_audit_event(
                db,
                action="AUTH_LOGIN_LOCKED",
                result="DENIED",
                actor_id=str(user.id),
                actor_username=user.username,
                actor_role=user.role,
                ip_address=ip,
                entity_type="user",
                entity_id=str(user.id),
                details="Login rejected during temporary throttling cooldown.",
            )
            db.commit()
            raise HTTPException(
                status_code=429,
                detail="Too many authentication attempts. Please retry later.",
                headers={"Retry-After": str(retry_s)},
            )

    if not user or not user.is_active or not verify_password(credentials.password, user.password_hash):
        if user:
            user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
            if user.failed_login_attempts >= settings.max_failed_logins:
                # Only trigger global cooldown at a higher threshold (pair throttling stops single-IP attacks first)
                user.locked_until = now_dt + timedelta(minutes=settings.lockout_minutes)
        create_audit_event(
            db,
            action="AUTH_LOGIN_FAILED",
            result="FAILED",
            actor_id=str(user.id) if user else None,
            actor_username=username,
            actor_role=user.role if user else "UNKNOWN",
            ip_address=ip,
            entity_type="user",
            entity_id=str(user.id) if user else username,
            details="Invalid credentials or inactive account.",
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    # Reset lockout on success
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now_dt

    idle_minutes = get_effective_idle_minutes(db)
    abs_minutes = max(idle_minutes, min(int(settings.session_max_hours) * 60, 480))

    token, jti, expires_at = create_access_token(
        user_id=user.id,
        username=user.username,
        role=user.role,
        expires_minutes=abs_minutes,
    )

    session = UserSession(
        jti=jti,
        user_id=user.id,
        ip_address=ip,
        user_agent=(request.headers.get("user-agent") or "")[:255],
        created_at=now_dt,
        last_seen_at=now_dt,
        expires_at=expires_at,
    )
    db.add(session)

    create_audit_event(
        db,
        action="AUTH_LOGIN_SUCCESS",
        result="SUCCESS",
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role,
        ip_address=ip,
        entity_type="session",
        entity_id=jti,
        details=f"Session issued (expires {expires_at.isoformat()}).",
    )
    db.commit()

    role_enum = Role(user.role)
    from ..rbac import ROLE_PERMISSIONS

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires_at.isoformat(),
        "idle_timeout_minutes": idle_minutes,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "name": user.name,
            "role": user.role,
            "is_active": user.is_active,
            "must_change_password": bool(user.must_change_password),
            "mfa_enabled": bool(user.mfa_enabled),
            "last_login_at": user.last_login_at.isoformat(),
        },
        "permissions": dict(ROLE_PERMISSIONS.get(role_enum, {})),
    }


@router.post("/api/v1/auth/logout")
def logout(
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now_dt = datetime.now(timezone.utc)
    if user.session_jti:
        session = db.query(UserSession).filter(UserSession.jti == user.session_jti).first()
        if session and session.revoked_at is None:
            session.revoked_at = now_dt
            session.revoked_reason = "user_logout"

    create_audit_event(
        db,
        action="AUTH_LOGOUT",
        result="SUCCESS",
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="session",
        entity_id=user.session_jti,
        details="User signed out and revoked session.",
    )
    db.commit()
    return {"message": "Signed out successfully."}


@router.get("/api/v1/auth/me")
def get_me(
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.query(User).filter(User.id == user.id).first()
    sess = (
        db.query(UserSession).filter(UserSession.jti == user.session_jti).first()
        if user.session_jti
        else None
    )
    return {
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "name": user.name,
            "role": user.role.value,
            "is_active": bool(record.is_active) if record else True,
            "mfa_enabled": bool(record.mfa_enabled) if record else False,
            "last_login_at": ensure_utc(record.last_login_at).isoformat() if record and record.last_login_at else None,
        },
        "permissions": user.permissions,
        "role_matrix": permissions_matrix_payload(),
        "environment": settings.env,
        "idle_timeout_minutes": get_effective_idle_minutes(db),
        "session_expires_at": ensure_utc(sess.expires_at).isoformat() if sess and sess.expires_at else None,
    }


@router.get("/api/v1/auth/sessions")
def list_my_sessions(
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id)
        .order_by(UserSession.created_at.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "id": r.id,
            "jti": r.jti[:10] + "...",
            "is_current": r.jti == user.session_jti,
            "ip_address": r.ip_address,
            "user_agent": r.user_agent,
            "created_at": ensure_utc(r.created_at).isoformat() if r.created_at else None,
            "last_seen_at": ensure_utc(r.last_seen_at).isoformat() if r.last_seen_at else None,
            "expires_at": ensure_utc(r.expires_at).isoformat() if r.expires_at else None,
            "revoked": r.revoked_at is not None,
            "revoked_reason": r.revoked_reason,
        }
        for r in rows
    ]


@router.delete("/api/v1/auth/sessions/{session_id}")
def revoke_session(
    session_id: int,
    user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.query(UserSession).filter(UserSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    if session.user_id != user.id and not user.has_permission("manage_users"):
        raise HTTPException(status_code=403, detail="Not authorized to revoke this session.")
    session.revoked_at = datetime.now(timezone.utc)
    session.revoked_reason = f"revoked_by:{user.username}"
    create_audit_event(
        db,
        action="AUTH_SESSION_REVOKED",
        result="SUCCESS",
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role.value,
        ip_address=user.ip_address,
        entity_type="session",
        entity_id=str(session.id),
    )
    db.commit()
    return {"message": "Session revoked."}


@router.post("/api/v1/auth/password-reset/request")
def request_password_reset(
    request: Request,
    body: PasswordResetRequest,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request) or "unknown"
    ident = body.identifier.strip().lower()
    ok_ip, retry_ip = _rl_check(f"pwreset:ip:{ip}", settings.pwreset_rate_limit, settings.pwreset_rate_window_s)
    ok_id, retry_id = _rl_check(f"pwreset:id:{ident}", max(3, settings.pwreset_rate_limit), settings.pwreset_rate_window_s)
    if not ok_ip or not ok_id:
        retry = max(retry_ip, retry_id)
        raise HTTPException(
            status_code=429,
            detail=f"Too many password reset requests. Retry in {retry} seconds.",
            headers={"Retry-After": str(retry)},
        )
    user = (
        db.query(User)
        .filter((func.lower(User.username) == ident) | (func.lower(User.email) == ident))
        .first()
    )
    response: dict = {
        "message": "If an active account matches that identifier, password recovery instructions have been generated.",
        "email_delivery": "smtp_configured" if settings.smtp_host else "not_configured",
    }
    if user and user.is_active:
        raw_token = generate_secure_token(32)
        prt = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
            requested_ip=ip,
        )
        db.add(prt)
        create_audit_event(
            db,
            action="AUTH_PASSWORD_RESET_REQUESTED",
            result="SUCCESS",
            actor_id=str(user.id),
            actor_username=user.username,
            actor_role=user.role,
            ip_address=ip,
            entity_type="user",
            entity_id=str(user.id),
        )
        db.commit()
        # NEVER expose reset token in production API responses!
        if not settings.is_production and not settings.smtp_host:
            response["dev_reset_token"] = raw_token
            response["dev_note"] = "Shown only in non-production environments without SMTP configured."
    return response


@router.post("/api/v1/auth/password-reset/confirm")
def confirm_password_reset(
    request: Request,
    body: PasswordResetConfirmRequest,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request) or "unknown"
    tok_prefix = hash_token(body.token)[:12]
    ok_ip, retry_ip = _rl_check(f"pwconfirm:ip:{ip}", settings.pwreset_rate_limit * 2, settings.pwreset_rate_window_s)
    ok_tk, retry_tk = _rl_check(f"pwconfirm:tok:{tok_prefix}", settings.pwreset_rate_limit, settings.pwreset_rate_window_s)
    if not ok_ip or not ok_tk:
        retry = max(retry_ip, retry_tk)
        raise HTTPException(
            status_code=429,
            detail=f"Too many password reset confirmation attempts. Retry in {retry} seconds.",
            headers={"Retry-After": str(retry)},
        )

    valid_pw, err = validate_password_strength(body.new_password)
    if not valid_pw:
        raise HTTPException(status_code=400, detail=err)

    t_hash = hash_token(body.token)
    prt = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == t_hash).first()
    now_dt = datetime.now(timezone.utc)
    if not prt or prt.used_at is not None or (ensure_utc(prt.expires_at) or now_dt) < now_dt:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    user = db.query(User).filter(User.id == prt.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Associated user account not found.")

    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    user.failed_login_attempts = 0
    user.locked_until = None
    prt.used_at = now_dt

    # Revoke all active sessions on password reset
    db.query(UserSession).filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).update(
        {"revoked_at": now_dt, "revoked_reason": "password_reset"}
    )

    create_audit_event(
        db,
        action="AUTH_PASSWORD_RESET_COMPLETED",
        result="SUCCESS",
        actor_id=str(user.id),
        actor_username=user.username,
        actor_role=user.role,
        ip_address=get_client_ip(request),
        entity_type="user",
        entity_id=str(user.id),
    )
    db.commit()
    return {"message": "Password updated successfully. Please sign in with your new password."}


# ---------------------------------------------------------------------------
# Administrator Account Provisioning & User Management
# ---------------------------------------------------------------------------

@router.get("/api/v1/users")
def list_users(
    user: AuthenticatedUser = Depends(require_permission("view_cases")),
    db: Session = Depends(get_db),
):
    # Auditors/Admins see full directory; Analysts/Reviewers see reviewer assignment list safely
    rows = db.query(User).order_by(User.id.asc()).all()
    can_manage = user.has_permission("manage_users") or user.has_permission("audit")
    return [
        {
            "id": r.id,
            "username": r.username,
            "name": r.name,
            "role": r.role,
            "email": r.email if can_manage else None,
            "is_active": bool(r.is_active),
            "mfa_enabled": bool(r.mfa_enabled),
            "last_login_at": ensure_utc(r.last_login_at).isoformat() if r.last_login_at else None,
            "created_at": ensure_utc(r.created_at).isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("/api/v1/users", status_code=201)
def create_user(
    body: UserCreateRequest,
    admin: AuthenticatedUser = Depends(require_permission("manage_users")),
    db: Session = Depends(get_db),
):
    valid_roles = {Role.ADMINISTRATOR.value, Role.ANALYST.value, Role.REVIEWER.value, Role.AUDITOR.value}
    if body.role not in valid_roles:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {sorted(valid_roles)}")
    valid_pw, err = validate_password_strength(body.password)
    if not valid_pw:
        raise HTTPException(status_code=400, detail=err)

    existing = (
        db.query(User)
        .filter((func.lower(User.username) == body.username.lower()) | (func.lower(User.email) == body.email.lower()))
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Username or email already exists.")

    new_user = User(
        username=body.username.strip(),
        email=body.email.strip().lower(),
        name=body.name.strip(),
        role=body.role,
        password_hash=hash_password(body.password),
        is_active=True,
        created_by=admin.username,
    )
    db.add(new_user)
    db.flush()

    create_audit_event(
        db,
        action="USER_CREATED",
        result="SUCCESS",
        actor_id=str(admin.id),
        actor_username=admin.username,
        actor_role=admin.role.value,
        ip_address=admin.ip_address,
        entity_type="user",
        entity_id=str(new_user.id),
        after_state={"username": new_user.username, "role": new_user.role, "is_active": True},
    )
    db.commit()
    return {"id": new_user.id, "username": new_user.username, "email": new_user.email, "name": new_user.name, "role": new_user.role, "is_active": True}


@router.patch("/api/v1/users/{target_user_id}")
def update_user(
    target_user_id: int,
    body: UserUpdateRequest,
    admin: AuthenticatedUser = Depends(require_permission("manage_users")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == target_user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    before = {"name": target.name, "email": target.email, "role": target.role, "is_active": target.is_active}

    if body.role is not None:
        valid_roles = {Role.ADMINISTRATOR.value, Role.ANALYST.value, Role.REVIEWER.value, Role.AUDITOR.value}
        if body.role not in valid_roles:
            raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {sorted(valid_roles)}")
        if target.id == admin.id and body.role != Role.ADMINISTRATOR.value:
            raise HTTPException(status_code=400, detail="Administrators cannot remove their own Administrator role.")
        if body.role != target.role:
            now_dt = datetime.now(timezone.utc)
            db.query(UserSession).filter(UserSession.user_id == target.id, UserSession.revoked_at.is_(None)).update(
                {"revoked_at": now_dt, "revoked_reason": "role_changed"}
            )
        target.role = body.role

    if body.name is not None:
        target.name = body.name.strip()
    if body.email is not None:
        target.email = body.email.strip().lower()
    if body.is_active is not None:
        if target.id == admin.id and not body.is_active:
            raise HTTPException(status_code=400, detail="Administrators cannot deactivate their own account.")
        target.is_active = body.is_active
        if not body.is_active:
            now_dt = datetime.now(timezone.utc)
            db.query(UserSession).filter(UserSession.user_id == target.id, UserSession.revoked_at.is_(None)).update(
                {"revoked_at": now_dt, "revoked_reason": "account_deactivated"}
            )
    if body.password is not None:
        ok, err = validate_password_strength(body.password)
        if not ok:
            raise HTTPException(status_code=400, detail=err)
        target.password_hash = hash_password(body.password)
        now_dt = datetime.now(timezone.utc)
        db.query(UserSession).filter(UserSession.user_id == target.id, UserSession.revoked_at.is_(None)).update(
            {"revoked_at": now_dt, "revoked_reason": "admin_password_reset"}
        )

    after = {"name": target.name, "email": target.email, "role": target.role, "is_active": target.is_active}
    create_audit_event(
        db,
        action="USER_UPDATED",
        result="SUCCESS",
        actor_id=str(admin.id),
        actor_username=admin.username,
        actor_role=admin.role.value,
        ip_address=admin.ip_address,
        entity_type="user",
        entity_id=str(target.id),
        before_state=before,
        after_state=after,
    )
    db.commit()
    return {"id": target.id, "username": target.username, **after}
