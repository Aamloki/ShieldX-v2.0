from __future__ import annotations

import os
import secrets
import warnings
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

VALID_ENVS = {"development", "demo", "production", "test"}


def _resolve_repo_root() -> Path:
    """Resolve repository root cleanly for both local runs and Docker (/app)."""
    here = Path(__file__).resolve()
    # backend/app/core/config.py -> parents[3] locally, parents[2] in Docker (/app/app/core/config.py)
    for candidate in (here.parents[2], here.parents[3] if len(here.parents) > 3 else here.parents[2]):
        if (candidate / "frontend" / "index.html").exists():
            return candidate
    return here.parents[2]


def _resolve_backend_dir() -> Path:
    """Directory where runtime artifacts (models, uploads, db, backups) live."""
    here = Path(__file__).resolve()
    return here.parents[2]


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(value: str | None, env: str) -> list[str]:
    if value:
        items = [x.strip() for x in value.split(",") if x.strip()]
        if items:
            return items
    if env == "production":
        return []
    return ["http://127.0.0.1:8000", "http://localhost:8000"]


@dataclass
class Settings:
    env: str = field(default_factory=lambda: os.getenv("SHIELDX_ENV", "development").strip().lower())
    app_name: str = "ShieldX"
    app_version: str = "2.0.0"
    api_prefix: str = "/api/v1"

    repo_root: Path = field(default_factory=_resolve_repo_root)
    backend_dir: Path = field(default_factory=_resolve_backend_dir)

    database_url: str = ""
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = field(default_factory=lambda: int(os.getenv("JWT_EXPIRE_MINUTES", "60")))
    session_idle_minutes: int = field(default_factory=lambda: int(os.getenv("SESSION_IDLE_MINUTES", "30")))

    storage_encryption_key: str = ""
    storage_dir: Path = field(default_factory=lambda: Path(os.getenv("STORAGE_DIR", "")))
    models_dir: Path = field(default_factory=lambda: Path(os.getenv("MODELS_DIR", "")))
    backups_dir: Path = field(default_factory=lambda: Path(os.getenv("BACKUPS_DIR", "")))
    max_upload_bytes: int = field(default_factory=lambda: int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024)

    allowed_origins: list[str] = field(default_factory=list)
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper())
    log_json: bool = field(default_factory=lambda: _parse_bool(os.getenv("LOG_JSON"), default=False))

    # Rate limits (requests per window seconds)
    login_rate_limit: int = field(default_factory=lambda: int(os.getenv("LOGIN_RATE_LIMIT", "10")))
    login_rate_window_s: int = field(default_factory=lambda: int(os.getenv("LOGIN_RATE_WINDOW_S", "300")))
    upload_rate_limit: int = field(default_factory=lambda: int(os.getenv("UPLOAD_RATE_LIMIT", "30")))
    upload_rate_window_s: int = field(default_factory=lambda: int(os.getenv("UPLOAD_RATE_WINDOW_S", "60")))
    max_failed_logins: int = field(default_factory=lambda: int(os.getenv("MAX_FAILED_LOGINS", "5")))
    lockout_minutes: int = field(default_factory=lambda: int(os.getenv("LOCKOUT_MINUTES", "15")))

    # Optional external integrations (strictly opt-in; never fake responses)
    sarvam_api_key: str | None = field(default_factory=lambda: os.getenv("SARVAM_API_KEY") or None)
    paddle_ocr_enabled: bool = field(default_factory=lambda: _parse_bool(os.getenv("PADDLE_OCR_ENABLED"), default=True))
    tesseract_cmd: str | None = field(default_factory=lambda: os.getenv("TESSERACT_CMD") or None)
    default_ocr_lang: str = field(default_factory=lambda: os.getenv("DEFAULT_OCR_LANG", "eng"))

    # DigiLocker authorized-source integration (must have real credentials to call)
    digilocker_client_id: str | None = field(default_factory=lambda: os.getenv("DIGILOCKER_CLIENT_ID") or None)
    digilocker_client_secret: str | None = field(default_factory=lambda: os.getenv("DIGILOCKER_CLIENT_SECRET") or None)
    digilocker_api_base: str | None = field(default_factory=lambda: os.getenv("DIGILOCKER_API_BASE") or None)
    digilocker_redirect_uri: str | None = field(default_factory=lambda: os.getenv("DIGILOCKER_REDIRECT_URI") or None)

    # Biometric provider ('local_heuristic', 'insightface', 'external')
    face_provider: str = field(default_factory=lambda: os.getenv("FACE_PROVIDER", "local_heuristic").strip().lower())
    face_match_threshold: float = field(default_factory=lambda: float(os.getenv("FACE_MATCH_THRESHOLD", "0.62")))
    face_review_threshold: float = field(default_factory=lambda: float(os.getenv("FACE_REVIEW_THRESHOLD", "0.45")))

    # Privacy / Retention defaults
    default_retention_days: int = field(default_factory=lambda: int(os.getenv("DEFAULT_RETENTION_DAYS", "365")))
    allow_demo_seed: bool = False
    require_https: bool = field(default_factory=lambda: _parse_bool(os.getenv("REQUIRE_HTTPS"), default=False))

    # Password reset / email hook (optional SMTP; dev shows token only outside prod)
    smtp_host: str | None = field(default_factory=lambda: os.getenv("SMTP_HOST") or None)
    bootstrap_admin_username: str | None = field(default_factory=lambda: os.getenv("BOOTSTRAP_ADMIN_USERNAME") or None)
    bootstrap_admin_password: str | None = field(default_factory=lambda: os.getenv("BOOTSTRAP_ADMIN_PASSWORD") or None)
    bootstrap_admin_email: str | None = field(default_factory=lambda: os.getenv("BOOTSTRAP_ADMIN_EMAIL") or None)

    def __post_init__(self) -> None:
        if self.env not in VALID_ENVS:
            raise ValueError(f"Invalid SHIELDX_ENV='{self.env}'. Must be one of {sorted(VALID_ENVS)}.")

        # Database URL
        default_db = self.backend_dir / ("shieldx_test.db" if self.env == "test" else "shieldx.db")
        raw_db = os.getenv("DATABASE_URL")
        self.database_url = raw_db.strip() if raw_db and raw_db.strip() else f"sqlite:///{default_db.as_posix()}"

        # Runtime directories
        self.storage_dir = Path(os.getenv("STORAGE_DIR", str(self.backend_dir / "storage"))).resolve()
        self.models_dir = Path(os.getenv("MODELS_DIR", str(self.backend_dir / "models"))).resolve()
        self.backups_dir = Path(os.getenv("BACKUPS_DIR", str(self.backend_dir / "backups"))).resolve()

        # CORS
        self.allowed_origins = _parse_origins(os.getenv("ALLOWED_ORIGINS"), self.env)

        # JWT secret validation
        raw_secret = (os.getenv("JWT_SECRET_KEY") or "").strip()
        weak_markers = {"change_this", "changeme", "secret", "your_secret", "example"}
        is_weak = len(raw_secret) < 24 or any(m in raw_secret.lower() for m in weak_markers)
        if self.env == "production":
            if not raw_secret or is_weak:
                raise RuntimeError(
                    "JWT_SECRET_KEY must be set to a strong random secret (>= 24 chars) in production."
                )
            self.jwt_secret_key = raw_secret
        else:
            if not raw_secret:
                # Deterministic dev-only warning + ephemeral key so server/tests never crash on import
                warnings.warn(
                    f"JWT_SECRET_KEY is not set in '{self.env}' environment; using an ephemeral key. "
                    "Set JWT_SECRET_KEY in .env for persistent sessions.",
                    stacklevel=2,
                )
                self.jwt_secret_key = secrets.token_urlsafe(48)
            else:
                self.jwt_secret_key = raw_secret

        # Encryption-at-rest key
        raw_enc_key = (os.getenv("STORAGE_ENCRYPTION_KEY") or "").strip()
        if self.env == "production" and not raw_enc_key:
            warnings.warn(
                "STORAGE_ENCRYPTION_KEY is not set in production; document encryption at rest will be DISABLED "
                "until configured.",
                stacklevel=2,
            )
        self.storage_encryption_key = raw_enc_key

        # Demo seed strictly gated
        self.allow_demo_seed = self.env == "demo" or _parse_bool(os.getenv("ENABLE_DEMO_SEED"), default=False)
        if self.env == "production":
            self.allow_demo_seed = False

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def is_demo(self) -> bool:
        return self.env == "demo"

    @property
    def frontend_dir(self) -> Path:
        return self.repo_root / "frontend"

    @property
    def digilocker_configured(self) -> bool:
        return bool(self.digilocker_client_id and self.digilocker_client_secret and self.digilocker_api_base)

    @property
    def sarvam_configured(self) -> bool:
        return bool(self.sarvam_api_key and "YOUR_SARVAM" not in self.sarvam_api_key)

    @property
    def encryption_configured(self) -> bool:
        return bool(self.storage_encryption_key)


settings = Settings()
