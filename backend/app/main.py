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
from .core.config import settings
from .core.logging_config import configure_logging, request_id_ctx
from .core.security import hash_password
from .database import SessionLocal, init_db
from .models import User
from .rbac import Role

configure_logging(level=settings.log_level, json_format=settings.log_json)
logger = logging.getLogger("shieldx.main")


def _bootstrap_accounts() -> None:
    """
    Create initial accounts safely:
      - In ANY environment: if BOOTSTRAP_ADMIN_USERNAME + BOOTSTRAP_ADMIN_PASSWORD are set, create admin if missing.
      - In `demo` or `development` ONLY (never production): seed default demo accounts if users table is empty.
    """
    db = SessionLocal()
    try:
        if settings.bootstrap_admin_username and settings.bootstrap_admin_password:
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
                        created_by="bootstrap",
                    )
                )
                db.commit()
                logger.info("Bootstrapped administrator account '%s'.", settings.bootstrap_admin_username)

        if settings.env in {"demo", "development"} and db.query(User).count() == 0:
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
            logger.info("Seeded default %s accounts (admin/analyst/reviewer/auditor).", settings.env)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    settings.models_dir.mkdir(parents=True, exist_ok=True)
    settings.backups_dir.mkdir(parents=True, exist_ok=True)
    init_db()
    _bootstrap_accounts()
    logger.info(
        "ShieldX %s started (env=%s, frontend=%s)",
        settings.app_version,
        settings.env,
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins if settings.allowed_origins else ["http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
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
