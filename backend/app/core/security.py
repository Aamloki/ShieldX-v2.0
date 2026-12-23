from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from .config import settings

try:
    import jwt as _pyjwt  # type: ignore

    PYJWT_AVAILABLE = True
except Exception:
    _pyjwt = None
    PYJWT_AVAILABLE = False

try:
    from pwdlib import PasswordHash as _PasswordHash  # type: ignore

    _password_hasher = _PasswordHash.recommended()
    PWDLIB_AVAILABLE = True
except Exception:
    _password_hasher = None
    PWDLIB_AVAILABLE = False


# ---------------------------------------------------------------------------
# Password Hashing (Argon2id via pwdlib; PBKDF2-SHA256 fallback if absent)
# ---------------------------------------------------------------------------

def _pbkdf2_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    iters = 260_000
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
    return f"pbkdf2_sha256${iters}${salt.hex()}${dk.hex()}"


def _pbkdf2_verify(password: str, stored: str) -> bool:
    try:
        _, iters_s, salt_hex, dk_hex = stored.split("$")
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iters_s),
        )
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


def hash_password(password: str) -> str:
    if PWDLIB_AVAILABLE and _password_hasher is not None:
        return _password_hasher.hash(password)
    return _pbkdf2_hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    if not hashed_password:
        return False
    if hashed_password.startswith("pbkdf2_sha256$"):
        return _pbkdf2_verify(password, hashed_password)
    if PWDLIB_AVAILABLE and _password_hasher is not None:
        try:
            return bool(_password_hasher.verify(password, hashed_password))
        except Exception:
            return False
    return False


def validate_password_strength(password: str) -> tuple[bool, str | None]:
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    has_letter = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_letter and has_digit):
        return False, "Password must contain both letters and numbers."
    return True, None


def password_hash_algorithm() -> str:
    return "Argon2id (pwdlib)" if PWDLIB_AVAILABLE else "PBKDF2-SHA256 (stdlib fallback)"


# ---------------------------------------------------------------------------
# JWT Access Tokens (PyJWT HS256; RFC-7519 HMAC-SHA256 fallback if absent)
# ---------------------------------------------------------------------------

def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def create_access_token(
    user_id: int,
    username: str,
    role: str,
    session_id: str | None = None,
    expires_minutes: int | None = None,
) -> tuple[str, str, datetime]:
    """Create a signed JWT and return (token, jti, expires_at_utc)."""
    ttl = expires_minutes if expires_minutes is not None else settings.jwt_expire_minutes
    now_dt = datetime.now(timezone.utc)
    expires_at = now_dt + timedelta(minutes=ttl)
    jti = session_id or secrets.token_hex(16)

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "jti": jti,
        "iat": int(now_dt.timestamp()),
        "exp": int(expires_at.timestamp()),
    }

    if PYJWT_AVAILABLE and _pyjwt is not None:
        token = _pyjwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
        return token, jti, expires_at

    header = {"alg": "HS256", "typ": "JWT"}
    h_enc = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_enc = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_enc}.{p_enc}".encode("ascii")
    sig = hmac.new(settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_enc}.{p_enc}.{_b64url_encode(sig)}", jti, expires_at


def decode_access_token(token: str) -> dict[str, Any]:
    if PYJWT_AVAILABLE and _pyjwt is not None:
        return dict(_pyjwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]))

    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid JWT format.")
    h_enc, p_enc, s_enc = parts
    signing_input = f"{h_enc}.{p_enc}".encode("ascii")
    expected_sig = hmac.new(settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    actual_sig = _b64url_decode(s_enc)
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid JWT signature.")
    payload = json.loads(_b64url_decode(p_enc).decode("utf-8"))
    exp = payload.get("exp")
    if exp is None or int(exp) < int(datetime.now(timezone.utc).timestamp()):
        raise ValueError("Token has expired.")
    return payload


def generate_secure_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
