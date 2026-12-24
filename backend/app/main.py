from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.routes import router as api_router
from .core.config import settings, validate_production_admin_password
from .core.logging_config import configure_logging, request_id_ctx
from .core.rate_limit import rate_limiter
from .core.security import hash_password
from .core.storage import secure_storage
from .database import SessionLocal, init_db
from .models import User
from .rbac import Role

configure_logging(level=settings.log_level, json_format=settings.log_json)
logger = logging.getLogger("shieldx.main")


def _bootstrap_accounts() -> None:
    """
    Create initial accounts safely:
      - In ANY environment: if BOOTSTRAP_ADMIN_USERNAME + BOOTSTRAP_ADMIN_PASSWORD are set, create admin if missing.
        In production, the password is strictly validated against length, complexity, and known demo/weak defaults.
      - In `demo` or `development` ONLY (never production, even if env vars are misused):
        seed default accounts if users table is empty.
    """
    db = SessionLocal()
    try:
        if settings.bootstrap_admin_username and settings.bootstrap_admin_password:
            if settings.is_production:
                ok_pw, pw_err = validate_production_admin_password(settings.bootstrap_admin_password)
                if not ok_pw:
                    raise RuntimeError(f"Refusing to bootstrap production administrator: {pw_err}")
            exists = db.query(User).filter(User.username == settings.bootstrap_admin_username).first()
            if not exists:
                db.add(
                    User(
                        username=settings.bootstrap_admin_username,
                        email=settings.bootstrap_admin_email or f"{settings.bootstrap_admin_username}@shieldx.local",
                        name="Platform Administrator",
                        role=Role.ADMINISTRATOR.value,
                        password_hash=hash_password(settings.bootstrap_admin_password),
                        is_active=True,
                        must_change_password=settings.is_production,
                        created_by="bootstrap",
                    )
                )
                db.commit()
                logger.info("Bootstrapped administrator account '%s'.", settings.bootstrap_admin_username)

        # Hard guard: automatic demo/default account creation is IMPOSSIBLE in production.
        if settings.is_production:
            if db.query(User).count() == 0:
                logger.warning(
                    "Production database has no user accounts yet. Provision an administrator explicitly using "
                    "'python scripts/create_admin.py' or set BOOTSTRAP_ADMIN_USERNAME / BOOTSTRAP_ADMIN_PASSWORD."
                )
            return

        if settings.env in {"demo", "development"} and settings.allow_demo_seed and db.query(User).count() == 0:
            defaults = [
                ("admin", "admin@shieldx.local", "Priya Sharma", Role.ADMINISTRATOR.value, "Admin1234!"),
                ("analyst", "analyst@shieldx.local", "Daniel Okafor", Role.ANALYST.value, "Analyst1234!"),
                ("reviewer", "reviewer@shieldx.local", "Lena Fischer", Role.REVIEWER.value, "Reviewer1234!"),
                ("auditor", "auditor@shieldx.local", "Marcus Lee", Role.AUDITOR.value, "Auditor1234!"),
            ]
            for username, email, name, role, pw in defaults:
                db.add(
                    User(
                        username=username,
                        email=email,
                        name=name,
                        role=role,
                        password_hash=hash_password(pw),
                        is_active=True,
                        created_by="dev_bootstrap",
                    )
                )
            db.commit()
            logger.info("Seeded default %s accounts (non-production only).", settings.env)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    settings.models_dir.mkdir(parents=True, exist_ok=True)
    settings.backups_dir.mkdir(parents=True, exist_ok=True)

    # Fail closed in production if document encryption is not active
    if settings.is_production and not secure_storage.encryption_active:
        raise RuntimeError(
            "Production startup aborted: mandatory AES-256-GCM document encryption is not active."
        )

    init_db()
    rate_limiter.ping_startup()
    _bootstrap_accounts()
    logger.info(
        "ShieldX %s started (env=%s, enc=%s, rl=%s, frontend=%s)",
        settings.app_version,
        settings.env,
        secure_storage.status.get("mode"),
        rate_limiter.backend_name,
        settings.frontend_dir,
    )
    yield
    logger.info("ShieldX shutting down.")


app = FastAPI(
    title="ShieldX Identity Intelligence API",
    description=(
        "Government-oriented, evidence-based AI identity intelligence, multilingual document "
        "verification, case management, and hash-linked audit platform."
    ),
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
)

class _PayloadTooLargeError(Exception):
    pass


class RequestSizeLimitMiddleware:
    """Pure ASGI middleware enforcing an overall HTTP request-body size limit.

    Rejects oversized requests with HTTP 413 before FastAPI parses multipart
    forms, runs OCR/image processing, or writes files/database records.
    Handles:
      - Valid Content-Length exceeding max_bytes (immediate 413, body unread)
      - Malformed or negative Content-Length headers (400)
      - Chunked / missing Content-Length streams (counted chunk-by-chunk;
        aborts as soon as cumulative bytes exceed max_bytes)
    """

    def __init__(self, app, max_bytes: int | None = None):
        self.app = app
        self._fixed_max_bytes = max_bytes

    @property
    def max_bytes(self) -> int:
        return self._fixed_max_bytes if self._fixed_max_bytes is not None else settings.max_request_bytes

    async def _send_error(self, scope, receive, send, status_code: int, detail: str) -> None:
        resp = JSONResponse(status_code=status_code, content={"detail": detail})
        await resp(scope, receive, send)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        limit = self.max_bytes
        if limit <= 0:
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        raw_cl = headers.get(b"content-length")
        if raw_cl is not None:
            try:
                content_length = int(raw_cl.decode("latin-1").strip())
                if content_length < 0:
                    raise ValueError("negative")
            except Exception:
                await self._send_error(scope, receive, send, 400, "Malformed Content-Length header.")
                return
            if content_length > limit:
                max_mb = max(1, round(limit / (1024 * 1024), 2))
                await self._send_error(
                    scope,
                    receive,
                    send,
                    413,
                    f"Request body exceeds the maximum allowed size ({max_mb} MB).",
                )
                return

        # Count streamed bytes for chunked / missing Content-Length requests
        bytes_seen = 0
        response_started = False

        async def limited_receive():
            nonlocal bytes_seen
            message = await receive()
            if message.get("type") == "http.request":
                body = message.get("body", b"") or b""
                bytes_seen += len(body)
                if bytes_seen > limit:
                    raise _PayloadTooLargeError()
            return message

        async def tracking_send(message):
            nonlocal response_started
            if message.get("type") == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _PayloadTooLargeError:
            if not response_started:
                max_mb = max(1, round(limit / (1024 * 1024), 2))
                await self._send_error(
                    scope,
                    receive,
                    send,
                    413,
                    f"Request body exceeds the maximum allowed size ({max_mb} MB).",
                )


app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins if settings.allowed_origins else ["http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Background-Poll"],
)


@app.middleware("http")
async def request_context_and_security_headers(request: Request, call_next):
    req_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    request_id_ctx.set(req_id)
    start = time.monotonic()

    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error.", "request_id": req_id})

    elapsed_ms = int((time.monotonic() - start) * 1000)
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
    if settings.require_https:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    logger.info(
        "%s %s -> %s (%dms)",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
        extra={
            "event": "http_request",
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": elapsed_ms,
        },
    )
    return response


app.include_router(api_router)

# Serve the ShieldX web interface from the same FastAPI app
if settings.frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(settings.frontend_dir), html=True), name="frontend")
