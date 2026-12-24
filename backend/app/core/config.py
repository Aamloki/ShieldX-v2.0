from __future__ import annotations

import base64
import os
import secrets
import warnings
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

VALID_ENVS = {"development", "demo", "production", "test"}
VALID_RATE_LIMIT_BACKENDS = {"memory", "database", "redis"}

WEAK_SECRET_MARKERS = (
    "change_this",
    "changeme",
    "secret",
    "your_secret",
    "your_key",
    "example",
    "placeholder",
    "default_key",
    "dev_key",
    "test_key",
    "password",
)

FORBIDDEN_PROD_PASSWORDS = {
    "admin1234!",
    "analyst1234!",
    "reviewer1234!",
    "auditor1234!",
    "admin123",
    "admin123!",
    "password123",
    "password123!",
    "changeme123!",
    "shieldx123!",
}


def _resolve_repo_root() -> Path:
    """Resolve repository root cleanly for both local runs and Docker (/app)."""
    here = Path(__file__).resolve()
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


def _parse_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [x.strip() for x in value.split(",") if x.strip()]


def normalize_database_url(raw_url: str | None) -> str:
    """Normalize PostgreSQL URLs to use psycopg v3 (postgresql+psycopg://).

    Render and many PaaS providers issue `postgres://` or `postgresql://` URLs.
    SQLAlchemy 2.0 rejects `postgres://` and defaults `postgresql://` to psycopg2,
    which is not installed in ShieldX (we ship `psycopg[binary]` v3).
    """
    url = (raw_url or "").strip()
    if not url:
        return ""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def validate_encryption_key(raw_key: str | None) -> tuple[bool, str | None]:
    """Validate STORAGE_ENCRYPTION_KEY strength without ever returning key material."""
    key = (raw_key or "").strip()
    if not key:
        return False, "STORAGE_ENCRYPTION_KEY is missing."
    low = key.lower()
    if any(m in low for m in WEAK_SECRET_MARKERS):
        return False, "STORAGE_ENCRYPTION_KEY contains a forbidden placeholder or weak marker."
    # Check if valid 32-byte base64url / standard base64 key
    try:
        decoded = base64.urlsafe_b64decode(key.encode("utf-8"))
        if len(decoded) == 32:
            if len(set(decoded)) < 8:
                return False, "STORAGE_ENCRYPTION_KEY has insufficient entropy."
            return True, None
    except Exception:
        pass
    # Otherwise require >= 32 characters with reasonable character variety
    if len(key) < 32:
        return (
            False,
            "STORAGE_ENCRYPTION_KEY must be a base64-encoded 32-byte key or a random passphrase of at least 32 characters.",
        )
    if len(set(key)) < 8:
        return False, "STORAGE_ENCRYPTION_KEY has insufficient entropy."
    return True, None


def validate_production_admin_password(password: str) -> tuple[bool, str | None]:
    pw = (password or "").strip()
    if pw.lower() in FORBIDDEN_PROD_PASSWORDS:
        return False, "BOOTSTRAP_ADMIN_PASSWORD matches a known default or demonstration password."
    if len(pw) < 12:
        return False, "BOOTSTRAP_ADMIN_PASSWORD must be at least 12 characters long in production."
    has_upper = any(c.isupper() for c in pw)
    has_lower = any(c.islower() for c in pw)
    has_digit = any(c.isdigit() for c in pw)
    has_sym = any(not c.isalnum() for c in pw)
    if sum((has_upper, has_lower, has_digit, has_sym)) < 3:
        return False, "BOOTSTRAP_ADMIN_PASSWORD must contain at least 3 of: uppercase, lowercase, digits, symbols."
    return True, None


def check_crypto_backend() -> bool:
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
        return True
    except Exception:
        return False


def validate_production_env(env_map: dict[str, str] | None = None) -> None:
    """
    Fail-closed production configuration validator.
    Raises RuntimeError with a clear, non-sensitive error message on any unsafe config.
    Never logs or echoes secret/key material.
    """
    get = (env_map.get if env_map is not None else os.getenv)

    # 1. Block unsafe demo flags in production
    raw_demo = get("ENABLE_DEMO_SEED")
    if _parse_bool(raw_demo, default=False):
        raise RuntimeError(
            "Unsafe production configuration: ENABLE_DEMO_SEED cannot be enabled when SHIELDX_ENV=production."
        )

    # 2. Strong JWT secret required
    raw_jwt = (get("JWT_SECRET_KEY") or "").strip()
    jwt_weak = len(raw_jwt) < 32 or any(m in raw_jwt.lower() for m in WEAK_SECRET_MARKERS)
    if not raw_jwt or jwt_weak:
        raise RuntimeError(
            "JWT_SECRET_KEY must be set to a strong random secret (>= 32 chars, no placeholder text) in production."
        )

    # 3. Mandatory document encryption at rest
    if not check_crypto_backend():
        raise RuntimeError(
            "Production requires the 'cryptography' package (AES-256-GCM) for mandatory document encryption at rest."
        )
    ok_enc, enc_err = validate_encryption_key(get("STORAGE_ENCRYPTION_KEY"))
    if not ok_enc:
        raise RuntimeError(f"Unsafe production configuration: {enc_err} Production refuses to start without valid encryption.")

    # 4. Shared rate-limit backend required (no process-local memory backend in production)
    raw_rl = (get("RATE_LIMIT_BACKEND") or "database").strip().lower()
    if raw_rl not in VALID_RATE_LIMIT_BACKENDS:
        raise RuntimeError(
            f"Invalid RATE_LIMIT_BACKEND='{raw_rl}'. Must be one of {sorted(VALID_RATE_LIMIT_BACKENDS)}."
        )
    if raw_rl == "memory":
        raise RuntimeError(
            "Unsafe production configuration: RATE_LIMIT_BACKEND='memory' is forbidden in production. "
            "Use 'redis' (with REDIS_URL) or 'database' for shared rate limiting."
        )
    if raw_rl == "redis" and not (get("REDIS_URL") or "").strip():
        raise RuntimeError(
            "Unsafe production configuration: REDIS_URL must be configured when RATE_LIMIT_BACKEND='redis'."
        )

    # 5. Validate bootstrap admin password if supplied
    b_user = (get("BOOTSTRAP_ADMIN_USERNAME") or "").strip()
    b_pw = (get("BOOTSTRAP_ADMIN_PASSWORD") or "").strip()
    if b_user or b_pw:
        if not (b_user and b_pw):
            raise RuntimeError(
                "Both BOOTSTRAP_ADMIN_USERNAME and BOOTSTRAP_ADMIN_PASSWORD must be provided together."
            )
        ok_pw, pw_err = validate_production_admin_password(b_pw)
        if not ok_pw:
            raise RuntimeError(f"Unsafe production configuration: {pw_err}")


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
    jwt_expire_minutes: int = field(default_factory=lambda: int(os.getenv("JWT_EXPIRE_MINUTES", "480")))
    session_idle_minutes: int = field(default_factory=lambda: int(os.getenv("SESSION_IDLE_MINUTES", "30")))
    session_max_hours: int = field(default_factory=lambda: int(os.getenv("SESSION_MAX_HOURS", "8")))

    storage_encryption_key: str = ""
    storage_encryption_previous_keys: list[str] = field(default_factory=list)
    require_encryption: bool = False
    storage_dir: Path = field(default_factory=lambda: Path(os.getenv("STORAGE_DIR", "")))
    models_dir: Path = field(default_factory=lambda: Path(os.getenv("MODELS_DIR", "")))
    backups_dir: Path = field(default_factory=lambda: Path(os.getenv("BACKUPS_DIR", "")))
    max_upload_bytes: int = field(default_factory=lambda: int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024)
    max_request_bytes: int = field(default_factory=lambda: int(os.getenv("MAX_REQUEST_MB", "25")) * 1024 * 1024)

    # Audit integrity & optional independent anchoring
    audit_hmac_key: str | None = field(default_factory=lambda: (os.getenv("AUDIT_HMAC_KEY") or "").strip() or None)
    audit_anchor_dir: Path | None = field(
        default_factory=lambda: Path(os.getenv("AUDIT_ANCHOR_DIR").strip()).resolve()
        if (os.getenv("AUDIT_ANCHOR_DIR") or "").strip()
        else None
    )
    audit_external_anchor_url: str | None = field(
        default_factory=lambda: (os.getenv("AUDIT_EXTERNAL_ANCHOR_URL") or "").strip() or None
    )

    allowed_origins: list[str] = field(default_factory=list)
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper())
    log_json: bool = field(default_factory=lambda: _parse_bool(os.getenv("LOG_JSON"), default=False))

    # Shared rate limiting
    rate_limit_backend: str = ""
    redis_url: str | None = field(default_factory=lambda: (os.getenv("REDIS_URL") or "").strip() or None)
    rate_limit_fail_closed: bool = False
    login_rate_limit: int = field(default_factory=lambda: int(os.getenv("LOGIN_RATE_LIMIT", "10")))
    login_rate_window_s: int = field(default_factory=lambda: int(os.getenv("LOGIN_RATE_WINDOW_S", "300")))
    pwreset_rate_limit: int = field(default_factory=lambda: int(os.getenv("PWRESET_RATE_LIMIT", "5")))
    pwreset_rate_window_s: int = field(default_factory=lambda: int(os.getenv("PWRESET_RATE_WINDOW_S", "300")))
    upload_rate_limit: int = field(default_factory=lambda: int(os.getenv("UPLOAD_RATE_LIMIT", "30")))
    upload_rate_window_s: int = field(default_factory=lambda: int(os.getenv("UPLOAD_RATE_WINDOW_S", "60")))
    max_failed_logins: int = field(default_factory=lambda: int(os.getenv("MAX_FAILED_LOGINS", "8")))
    lockout_minutes: int = field(default_factory=lambda: int(os.getenv("LOCKOUT_MINUTES", "10")))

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

        # Database URL (normalize Render postgres:// / postgresql:// to psycopg v3)
        default_db = self.backend_dir / ("shieldx_test.db" if self.env == "test" else "shieldx.db")
        normalized_db = normalize_database_url(os.getenv("DATABASE_URL"))
        self.database_url = normalized_db if normalized_db else f"sqlite:///{default_db.as_posix()}"

        # Runtime directories
        self.storage_dir = Path(os.getenv("STORAGE_DIR", str(self.backend_dir / "storage"))).resolve()
        self.models_dir = Path(os.getenv("MODELS_DIR", str(self.backend_dir / "models"))).resolve()
        self.backups_dir = Path(os.getenv("BACKUPS_DIR", str(self.backend_dir / "backups"))).resolve()

        # CORS
        self.allowed_origins = _parse_origins(os.getenv("ALLOWED_ORIGINS"), self.env)

        # Rate limiting backend selection
        raw_rl = (os.getenv("RATE_LIMIT_BACKEND") or "").strip().lower()
        if not raw_rl:
            self.rate_limit_backend = "database" if self.env == "production" else "memory"
        elif raw_rl in VALID_RATE_LIMIT_BACKENDS:
            self.rate_limit_backend = raw_rl
        else:
            raise ValueError(
                f"Invalid RATE_LIMIT_BACKEND='{raw_rl}'. Must be one of {sorted(VALID_RATE_LIMIT_BACKENDS)}."
            )
        self.rate_limit_fail_closed = _parse_bool(
            os.getenv("RATE_LIMIT_FAIL_CLOSED"),
            default=(self.env == "production"),
        )

        # Strict fail-closed validation in production
        if self.env == "production":
            validate_production_env()
            self.jwt_secret_key = (os.getenv("JWT_SECRET_KEY") or "").strip()
            self.storage_encryption_key = (os.getenv("STORAGE_ENCRYPTION_KEY") or "").strip()
            self.require_encryption = True
            self.allow_demo_seed = False
        else:
            raw_secret = (os.getenv("JWT_SECRET_KEY") or "").strip()
            if not raw_secret:
                warnings.warn(
                    f"JWT_SECRET_KEY is not set in '{self.env}' environment; using an ephemeral key. "
                    "Set JWT_SECRET_KEY in .env for persistent sessions.",
                    stacklevel=2,
                )
                self.jwt_secret_key = secrets.token_urlsafe(48)
            else:
                self.jwt_secret_key = raw_secret

            self.storage_encryption_key = (os.getenv("STORAGE_ENCRYPTION_KEY") or "").strip()
            self.require_encryption = _parse_bool(os.getenv("REQUIRE_ENCRYPTION"), default=False)
            if self.require_encryption:
                ok_enc, enc_err = validate_encryption_key(self.storage_encryption_key)
                if not ok_enc or not check_crypto_backend():
                    raise RuntimeError(enc_err or "REQUIRE_ENCRYPTION=true requires the 'cryptography' package.")
            self.allow_demo_seed = self.env == "demo" or _parse_bool(os.getenv("ENABLE_DEMO_SEED"), default=False)

        self.storage_encryption_previous_keys = _parse_csv(os.getenv("STORAGE_ENCRYPTION_PREVIOUS_KEYS"))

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

    @property
    def audit_hmac_configured(self) -> bool:
        return bool(self.audit_hmac_key)

    @property
    def external_audit_anchor_configured(self) -> bool:
        return bool(self.audit_external_anchor_url)


settings = Settings()
