from __future__ import annotations

import base64
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import (
    settings,
    validate_encryption_key,
    validate_production_admin_password,
    validate_production_env,
)
from backend.app.core.rate_limit import (
    DatabaseRateLimiter,
    InMemoryRateLimiter,
    RateLimitBackendUnavailable,
    rate_limiter,
)
from backend.app.core.security import create_access_token, hash_password
from backend.app.core.storage import MAGIC_V2, SecureStorage
from backend.app.database import SessionLocal, init_db
from backend.app.main import app
from backend.app.models import SystemSetting, User, UserSession
from backend.app.rbac import Role


def _ensure_sec_users() -> None:
    init_db()
    db = SessionLocal()
    try:
        for u, e, n, r, pw in [
            ("sec_admin", "sec_admin@test.local", "Sec Admin", Role.ADMINISTRATOR.value, "SecAdmin!Pass99"),
            ("sec_analyst", "sec_analyst@test.local", "Sec Analyst", Role.ANALYST.value, "SecAnalyst!Pass99"),
            ("sec_victim", "sec_victim@test.local", "Sec Victim", Role.REVIEWER.value, "SecVictim!Pass99"),
        ]:
            if not db.query(User).filter(User.username == u).first():
                db.add(User(username=u, email=e, name=n, role=r, password_hash=hash_password(pw), is_active=True))
        db.commit()
    finally:
        db.close()


def _login(client: TestClient, username: str, password: str) -> tuple[str, dict[str, str]]:
    r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    tok = r.json()["access_token"]
    return tok, {"Authorization": f"Bearer {tok}"}


# ---------------------------------------------------------------------------
# 1. Server-side idle session timeout, revocation, logout & passive polling
# ---------------------------------------------------------------------------

def test_server_side_idle_timeout_and_polling_does_not_extend():
    _ensure_sec_users()
    rate_limiter.reset()
    with TestClient(app) as client:
        tok, hdr = _login(client, "sec_admin", "SecAdmin!Pass99")

        # Active request works
        assert client.get("/api/v1/auth/me", headers=hdr).status_code == 200

        # Backdate session last_seen_at past the idle window (default 30m)
        db = SessionLocal()
        try:
            u = db.query(User).filter(User.username == "sec_admin").first()
            sess = (
                db.query(UserSession)
                .filter(UserSession.user_id == u.id, UserSession.revoked_at.is_(None))
                .order_by(UserSession.id.desc())
                .first()
            )
            assert sess is not None
            sess_id = sess.id
            stale_time = datetime.now(timezone.utc) - timedelta(minutes=29)
            sess.last_seen_at = stale_time
            db.commit()
        finally:
            db.close()

        # Passive background polling must NOT extend last_seen_at
        poll_r = client.get("/api/v1/notifications", headers={**hdr, "X-Background-Poll": "1"})
        assert poll_r.status_code == 200
        db = SessionLocal()
        try:
            sess = db.query(UserSession).filter(UserSession.id == sess_id).first()
            assert abs((sess.last_seen_at.replace(tzinfo=timezone.utc) - stale_time).total_seconds()) < 2
            # Push past idle timeout (35 minutes ago)
            sess.last_seen_at = datetime.now(timezone.utc) - timedelta(minutes=35)
            db.commit()
        finally:
            db.close()

        # Next request (even privileged admin!) MUST be rejected with 401
        expired_r = client.get("/api/v1/auth/me", headers=hdr)
        assert expired_r.status_code == 401
        assert "inactivity" in expired_r.json()["detail"].lower()

        # Confirm session was marked revoked server-side with reason=idle_timeout
        db = SessionLocal()
        try:
            sess = db.query(UserSession).filter(UserSession.id == sess_id).first()
            assert sess.revoked_at is not None
            assert sess.revoked_reason == "idle_timeout"
        finally:
            db.close()


def test_logout_revokes_session_and_rejects_untracked_jwt():
    _ensure_sec_users()
    rate_limiter.reset()
    with TestClient(app) as client:
        _, hdr = _login(client, "sec_analyst", "SecAnalyst!Pass99")
        assert client.get("/api/v1/auth/me", headers=hdr).status_code == 200
        assert client.post("/api/v1/auth/logout", headers=hdr).status_code == 200
        assert client.get("/api/v1/auth/me", headers=hdr).status_code == 401

        # Forged / untracked JWT with valid signature but no UserSession row MUST be rejected
        db = SessionLocal()
        try:
            u = db.query(User).filter(User.username == "sec_analyst").first()
        finally:
            db.close()
        orphan_tok, _, _ = create_access_token(user_id=u.id, username=u.username, role=u.role)
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {orphan_tok}"}).status_code == 401


def test_expired_session_rejected_even_if_jwt_valid():
    _ensure_sec_users()
    rate_limiter.reset()
    with TestClient(app) as client:
        _, hdr = _login(client, "sec_analyst", "SecAnalyst!Pass99")
        db = SessionLocal()
        try:
            u = db.query(User).filter(User.username == "sec_analyst").first()
            sess = db.query(UserSession).filter(UserSession.user_id == u.id).order_by(UserSession.id.desc()).first()
            sess.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()
        finally:
            db.close()
        assert client.get("/api/v1/auth/me", headers=hdr).status_code == 401


# ---------------------------------------------------------------------------
# 2. Mandatory production encryption & SXENC2 key rotation
# ---------------------------------------------------------------------------

def test_production_env_fails_closed_without_valid_encryption_key():
    good_jwt = "a" * 40 + "_R9!zX7mQ2vP4wK8"
    good_enc = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")

    # Missing encryption key -> RuntimeError
    with pytest.raises(RuntimeError, match="STORAGE_ENCRYPTION_KEY"):
        validate_production_env({"JWT_SECRET_KEY": good_jwt, "STORAGE_ENCRYPTION_KEY": ""})

    # Weak placeholder key -> RuntimeError (and must NOT leak key text!)
    weak_key = "change_this_placeholder_key_value_1234567890"
    with pytest.raises(RuntimeError) as exc:
        validate_production_env({"JWT_SECRET_KEY": good_jwt, "STORAGE_ENCRYPTION_KEY": weak_key})
    assert weak_key not in str(exc.value)

    # Valid production env passes
    validate_production_env({
        "JWT_SECRET_KEY": good_jwt,
        "STORAGE_ENCRYPTION_KEY": good_enc,
        "RATE_LIMIT_BACKEND": "database",
    })


def test_storage_sxenc2_enforces_encryption_and_rotates_keys(tmp_path: Path):
    old_key = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")
    new_key = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")

    # Refuses plaintext when require_encryption=True
    unconfigured = SecureStorage(root_dir=tmp_path / "unenc", raw_key="", require_encryption=True)
    with pytest.raises(RuntimeError, match="plaintext"):
        unconfigured.save_bytes(b"secret", request_id="r1", suffix=".bin")

    # Save under old key -> SXENC2 envelope
    s_old = SecureStorage(root_dir=tmp_path / "enc", raw_key=old_key, require_encryption=True)
    rel, is_enc, _ = s_old.save_bytes(b"IDENTITY_DOC_PAYLOAD", request_id="case1", suffix=".png")
    assert is_enc is True
    raw_on_disk = (tmp_path / "enc" / rel).read_bytes()
    assert raw_on_disk.startswith(MAGIC_V2)
    assert b"IDENTITY_DOC_PAYLOAD" not in raw_on_disk

    # Key rotation: new primary + old in previous_keys reads cleanly & re-encrypts
    s_rot = SecureStorage(
        root_dir=tmp_path / "enc",
        raw_key=new_key,
        previous_keys=[old_key],
        require_encryption=True,
    )
    assert s_rot.read_bytes(rel) == b"IDENTITY_DOC_PAYLOAD"
    rotated, new_kid = s_rot.reencrypt_file(rel)
    assert rotated is True
    assert new_kid == s_rot.active_key_id

    # After removing old key, rotated file STILL decrypts with only new key!
    s_new_only = SecureStorage(root_dir=tmp_path / "enc", raw_key=new_key, require_encryption=True)
    assert s_new_only.read_bytes(rel) == b"IDENTITY_DOC_PAYLOAD"
    # Second rotate is a no-op
    rotated2, _ = s_new_only.reencrypt_file(rel)
    assert rotated2 is False


# ---------------------------------------------------------------------------
# 3. Shared database rate limiter, fail-closed policy & DoS-resistant login
# ---------------------------------------------------------------------------

def test_database_rate_limiter_shared_and_production_rejects_memory():
    good_jwt = "b" * 40 + "_Q7!mK9xZ2pR5wL1"
    good_enc = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")

    # Memory backend forbidden in production
    with pytest.raises(RuntimeError, match="memory"):
        validate_production_env({
            "JWT_SECRET_KEY": good_jwt,
            "STORAGE_ENCRYPTION_KEY": good_enc,
            "RATE_LIMIT_BACKEND": "memory",
        })

    # Redis without REDIS_URL forbidden in production
    with pytest.raises(RuntimeError, match="REDIS_URL"):
        validate_production_env({
            "JWT_SECRET_KEY": good_jwt,
            "STORAGE_ENCRYPTION_KEY": good_enc,
            "RATE_LIMIT_BACKEND": "redis",
        })

    # Two independent DatabaseRateLimiter instances share state via DB!
    init_db()
    rl_a = DatabaseRateLimiter()
    rl_b = DatabaseRateLimiter()
    bucket = "test:shared:worker_check"
    rl_a.reset(bucket)
    assert rl_a.check(bucket, 2, 60)[0] is True
    assert rl_b.check(bucket, 2, 60)[0] is True
    allowed, retry = rl_a.check(bucket, 2, 60)
    assert allowed is False
    assert retry >= 1
    rl_a.reset(bucket)


def test_rate_limiter_fail_closed_startup_and_runtime_503():
    _ensure_sec_users()

    class BrokenBackend:
        name = "redis"
        def ping(self): raise ConnectionError("down")
        def check(self, *a, **kw): raise ConnectionError("down")
        def reset(self, *a, **kw): pass

    orig_fc = settings.rate_limit_fail_closed
    orig_backend = rate_limiter._backend
    settings.rate_limit_fail_closed = True
    try:
        # 1. Fail-closed on startup when shared backend is down
        rate_limiter.reconfigure(BrokenBackend())
        with pytest.raises(RuntimeError, match="unavailable at startup"):
            rate_limiter.ping_startup()

        # 2. Fail-closed at runtime -> HTTP 503 with Retry-After
        rate_limiter.reconfigure(orig_backend)
        with TestClient(app) as client:
            rate_limiter.reconfigure(BrokenBackend())
            r = client.post("/api/v1/auth/login", json={"username": "sec_admin", "password": "wrong"})
            assert r.status_code == 503
            assert "Retry-After" in r.headers
            rp = client.post("/api/v1/auth/password-reset/request", json={"identifier": "sec_admin"})
            assert rp.status_code == 503
    finally:
        settings.rate_limit_fail_closed = orig_fc
        rate_limiter.reconfigure(orig_backend)


def test_password_reset_throttling_and_uniform_response():
    _ensure_sec_users()
    rate_limiter.reset()
    with TestClient(app) as client:
        r_exist = client.post("/api/v1/auth/password-reset/request", json={"identifier": "sec_admin"})
        r_miss = client.post("/api/v1/auth/password-reset/request", json={"identifier": "nonexistent_user_xyz"})
        assert r_exist.status_code == 200 and r_miss.status_code == 200
        assert r_exist.json()["message"] == r_miss.json()["message"]

        # Exhaust IP reset quota -> 429 with Retry-After
        got_429 = False
        for _ in range(8):
            r = client.post("/api/v1/auth/password-reset/request", json={"identifier": "someone_else"})
            if r.status_code == 429:
                got_429 = True
                assert "Retry-After" in r.headers
                break
        assert got_429 is True


# ---------------------------------------------------------------------------
# 4. Production blocks demo seed & predictable bootstrap credentials
# ---------------------------------------------------------------------------

def test_production_blocks_demo_seed_and_default_admin_passwords():
    good_jwt = "c" * 40 + "_M4!kN8xV2pR6wZ3"
    good_enc = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")

    with pytest.raises(RuntimeError, match="ENABLE_DEMO_SEED"):
        validate_production_env({
            "JWT_SECRET_KEY": good_jwt,
            "STORAGE_ENCRYPTION_KEY": good_enc,
            "ENABLE_DEMO_SEED": "true",
        })

    # Reject predictable demo password in production bootstrap
    ok, err = validate_production_admin_password("Admin1234!")
    assert ok is False
    assert "default" in (err or "").lower() or "demonstration" in (err or "").lower()

    with pytest.raises(RuntimeError, match="BOOTSTRAP_ADMIN_PASSWORD"):
        validate_production_env({
            "JWT_SECRET_KEY": good_jwt,
            "STORAGE_ENCRYPTION_KEY": good_enc,
            "BOOTSTRAP_ADMIN_USERNAME": "prodadmin",
            "BOOTSTRAP_ADMIN_PASSWORD": "Admin1234!",
        })

    # Strong unique password passes
    ok_strong, _ = validate_production_admin_password("G0v!Shield#2026_Unique")
    assert ok_strong is True


def test_frontend_bundle_contains_no_hardcoded_demo_passwords():
    app_js = Path("frontend/app.js").read_text(encoding="utf-8")
    for pw in ("Admin1234!", "Analyst1234!", "Reviewer1234!", "Auditor1234!"):
        assert pw not in app_js


# ---------------------------------------------------------------------------
# 5. Session timeout DB override uses SystemSetting.value_json cleanly
# ---------------------------------------------------------------------------

def test_session_timeout_setting_override_works():
    from backend.app.rbac import get_effective_idle_minutes

    init_db()
    db = SessionLocal()
    try:
        existing = db.query(SystemSetting).filter(SystemSetting.key == "session_timeout_minutes").first()
        prev_val = existing.value_json if existing else None
        if existing:
            existing.value_json = 12
        else:
            db.add(SystemSetting(key="session_timeout_minutes", value_json=12, updated_by="test"))
        db.commit()
        assert get_effective_idle_minutes(db) == 12
        # Restore
        row = db.query(SystemSetting).filter(SystemSetting.key == "session_timeout_minutes").first()
        if prev_val is None and not existing:
            db.delete(row)
        elif row:
            row.value_json = prev_val
        db.commit()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 6. Overall HTTP request-size limit middleware (413 / 400 / chunked)
# ---------------------------------------------------------------------------

def test_request_size_limit_middleware_rejects_oversized_and_malformed():
    from backend.app.models import Screening

    _ensure_sec_users()
    rate_limiter.reset()
    orig_max = settings.max_request_bytes
    settings.max_request_bytes = 2048  # 2 KB for fast deterministic testing
    try:
        with TestClient(app) as client:
            # 1. Malformed Content-Length -> 400
            r_bad = client.post(
                "/api/v1/auth/login",
                content=b"{}",
                headers={"Content-Type": "application/json", "Content-Length": "abc"},
            )
            assert r_bad.status_code == 400

            # 2. Negative Content-Length -> 400
            r_neg = client.post(
                "/api/v1/auth/login",
                content=b"{}",
                headers={"Content-Type": "application/json", "Content-Length": "-5"},
            )
            assert r_neg.status_code == 400

            # 3. Just below limit -> accepted by middleware (401 auth failure, NOT 413)
            r_ok = client.post(
                "/api/v1/auth/login",
                content=b'{"username":"nobody","password":"x"}',
                headers={"Content-Type": "application/json"},
            )
            assert r_ok.status_code == 401

            # 4. Just above limit (2049 bytes) -> 413 before handler executes
            r_over = client.post(
                "/api/v1/auth/login",
                content=b"{" + b" " * 2048 + b"}",
                headers={"Content-Type": "application/json"},
            )
            assert r_over.status_code == 413
            assert "maximum allowed size" in r_over.json()["detail"].lower()

            # 5. Multiple-file multipart upload exceeding total limit -> 413, no DB record created
            db = SessionLocal()
            before_count = db.query(Screening).count()
            db.close()

            _, hdr = _login(client, "sec_analyst", "SecAnalyst!Pass99")
            r_multi = client.post(
                "/api/v1/verify/document",
                headers=hdr,
                files={
                    "document": ("a.png", b"\x89PNG\r\n\x1a\n" + b"0" * 1200, "image/png"),
                    "selfie": ("b.png", b"\x89PNG\r\n\x1a\n" + b"1" * 1200, "image/png"),
                },
            )
            assert r_multi.status_code == 413

            db = SessionLocal()
            after_count = db.query(Screening).count()
            db.close()
            assert after_count == before_count
    finally:
        settings.max_request_bytes = orig_max


# ---------------------------------------------------------------------------
# 7. Audit-log integrity, HMAC anchor signing, tamper detection & honest status
# ---------------------------------------------------------------------------

def test_audit_chain_hmac_anchor_and_tamper_detection(tmp_path: Path):
    from backend.app.audit import AuditLog
    from backend.app.audit_service import create_audit_backup, create_audit_event
    from backend.app.audit_verify import verify_audit_chain_db
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from backend.app.database import Base

    engine = create_engine(f"sqlite:///{(tmp_path / 'audit_test.db').as_posix()}")
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine)
    db = TestSession()

    orig_backups = settings.backups_dir
    orig_anchor = settings.audit_anchor_dir
    orig_hmac = settings.audit_hmac_key
    orig_ext = settings.audit_external_anchor_url
    settings.backups_dir = tmp_path / "backups"
    settings.audit_anchor_dir = tmp_path / "anchors"
    settings.audit_hmac_key = "separate-audit-hmac-secret-key-for-testing-only-1234"
    settings.audit_external_anchor_url = None
    try:
        create_audit_event(db, action="EVT_ONE", result="SUCCESS", actor_username="admin")
        create_audit_event(db, action="EVT_TWO", result="SUCCESS", actor_username="analyst")
        create_audit_event(db, action="EVT_THREE", result="SUCCESS", actor_username="reviewer")
        db.commit()

        manifest = create_audit_backup(db)
        assert manifest["hmac_signed"] is True
        assert (settings.audit_anchor_dir / "latest_anchor.json").exists()

        # Valid chain + signed anchor passes, and honestly reports external anchoring UNAVAILABLE
        ok_rep = verify_audit_chain_db(db)
        assert ok_rep["valid"] is True
        assert ok_rep["anchor_check"]["hmac_verified"] is True
        assert ok_rep["anchor_check"]["backup_file_verified"] is True
        assert ok_rep["external_anchoring"]["external_anchoring_status"] == "UNAVAILABLE"

        # Tamper with a row payload -> HASH_MISMATCH detected
        row2 = db.query(AuditLog).filter(AuditLog.action == "EVT_TWO").first()
        orig_action = row2.action
        row2.action = "EVT_TAMPERED"
        db.commit()
        bad_rep = verify_audit_chain_db(db)
        assert bad_rep["valid"] is False
        assert any("HASH_MISMATCH" in f["issues"] for f in bad_rep["failed_events"])

        # Restore row2, tamper with backup JSONL -> backup_file_verified is False
        row2.action = orig_action
        db.commit()
        backup_file = settings.backups_dir / "audit" / manifest["backup_file"]
        backup_file.write_text(backup_file.read_text(encoding="utf-8") + "corrupted\n", encoding="utf-8")
        corrupt_rep = verify_audit_chain_db(db)
        assert corrupt_rep["valid"] is False
        assert corrupt_rep["anchor_check"]["backup_file_verified"] is False
    finally:
        settings.backups_dir = orig_backups
        settings.audit_anchor_dir = orig_anchor
        settings.audit_hmac_key = orig_hmac
        settings.audit_external_anchor_url = orig_ext
        db.close()
        engine.dispose()


# ---------------------------------------------------------------------------
# 8. Distributable ZIP exclusion rules
# ---------------------------------------------------------------------------

def test_build_dist_excludes_sensitive_artefacts():
    import importlib.util

    spec = importlib.util.spec_from_file_location("build_dist", Path("scripts/build_dist.py"))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    # Must exclude sensitive runtime artefacts
    for forbidden in (
        ".env",
        ".env.production",
        "backend/shieldx.db",
        "backend/shieldx.db-shm",
        "backend/shieldx.db-wal",
        "backend/backups/audit/audit_backup_20260101.jsonl",
        "backend/backups/audit/latest_anchor.json",
        "backend/storage/documents/secret.png",
        "backend/logs/app.log",
        "certs/private.key",
        "dist/ShieldX-v2-updated.zip",
        ".venv/lib/site.py",
    ):
        assert mod.is_excluded(Path(forbidden)) is True, f"Should exclude {forbidden}"

    # Must preserve legitimate source, migrations, and example env files
    for allowed in (
        ".env.example",
        ".env.production.example",
        "backend/app/main.py",
        "backend/app/audit.py",
        "backend/app/migrations.py",
        "frontend/app.js",
        "deploy/nginx.conf.example",
        "INSTALL.md",
    ):
        assert mod.is_excluded(Path(allowed)) is False, f"Should include {allowed}"
