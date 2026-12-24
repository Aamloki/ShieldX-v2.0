from __future__ import annotations

import logging
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from .config import settings

logger = logging.getLogger("shieldx.rate_limit")


class RateLimitBackendUnavailable(RuntimeError):
    """Raised when a required shared rate-limit backend is unavailable (fail-closed)."""


class InMemoryRateLimiter:
    """Process-local sliding-window limiter (development/demo/test ONLY — forbidden in production)."""

    name = "memory"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(q[0] + window_seconds - now))
                return False, retry_after
            q.append(now)
            return True, 0

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._buckets.clear()
            else:
                self._buckets.pop(key, None)

    def ping(self) -> bool:
        return True


class DatabaseRateLimiter:
    """
    Shared sliding-window rate limiter persisted in the application database.
    Works across workers, processes, and server instances sharing PostgreSQL/SQL DB.
    """

    name = "database"

    def __init__(self) -> None:
        self._last_prune = 0.0

    def ping(self) -> bool:
        from sqlalchemy import text
        from ..database import engine

        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        from ..database import SessionLocal
        from ..models import RateLimitEvent, ensure_utc

        now_dt = datetime.now(timezone.utc)
        cutoff = now_dt - timedelta(seconds=window_seconds)
        expires_at = now_dt + timedelta(seconds=window_seconds)
        bucket = key[:192]

        db = SessionLocal()
        try:
            # Opportunistically purge expired rows globally every ~60s
            mono = time.monotonic()
            if mono - self._last_prune > 60:
                db.query(RateLimitEvent).filter(RateLimitEvent.expires_at < now_dt).delete(synchronize_session=False)
                self._last_prune = mono

            active_rows = (
                db.query(RateLimitEvent.created_at)
                .filter(RateLimitEvent.bucket_key == bucket, RateLimitEvent.created_at > cutoff)
                .order_by(RateLimitEvent.created_at.asc())
                .all()
            )
            if len(active_rows) >= limit:
                oldest = ensure_utc(active_rows[0][0]) or now_dt
                retry_after = max(1, int((oldest + timedelta(seconds=window_seconds) - now_dt).total_seconds()))
                db.commit()
                return False, retry_after

            db.add(RateLimitEvent(bucket_key=bucket, created_at=now_dt, expires_at=expires_at))
            db.commit()
            return True, 0
        finally:
            db.close()

    def reset(self, key: str | None = None) -> None:
        from ..database import SessionLocal
        from ..models import RateLimitEvent

        db = SessionLocal()
        try:
            q = db.query(RateLimitEvent)
            if key is not None:
                q = q.filter(RateLimitEvent.bucket_key == key[:192])
            q.delete(synchronize_session=False)
            db.commit()
        finally:
            db.close()


class RedisRateLimiter:
    """
    Distributed Redis sorted-set sliding-window rate limiter.
    Atomic across workers, containers, and horizontally scaled app instances.
    """

    name = "redis"

    def __init__(self, redis_url: str) -> None:
        try:
            import redis  # type: ignore
        except Exception as exc:
            raise RuntimeError(
                "RATE_LIMIT_BACKEND='redis' requires the 'redis' Python package to be installed."
            ) from exc
        self._client = redis.Redis.from_url(
            redis_url,
            socket_timeout=2.0,
            socket_connect_timeout=2.0,
            decode_responses=True,
        )

    def ping(self) -> bool:
        return bool(self._client.ping())

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        now_ms = int(time.time() * 1000)
        window_ms = window_seconds * 1000
        cutoff_ms = now_ms - window_ms
        rkey = f"shieldx:rl:{key}"
        member = f"{now_ms}:{secrets.token_hex(6)}"

        pipe = self._client.pipeline(transaction=True)
        pipe.zremrangebyscore(rkey, 0, cutoff_ms)
        pipe.zcard(rkey)
        pipe.zrange(rkey, 0, 0, withscores=True)
        _, count, oldest = pipe.execute()

        if int(count) >= limit:
            oldest_ms = int(oldest[0][1]) if oldest else now_ms
            retry_after = max(1, int((oldest_ms + window_ms - now_ms) / 1000))
            return False, retry_after

        pipe = self._client.pipeline(transaction=True)
        pipe.zadd(rkey, {member: now_ms})
        pipe.pexpire(rkey, window_ms)
        pipe.execute()
        return True, 0

    def reset(self, key: str | None = None) -> None:
        if key is None:
            keys = list(self._client.scan_iter(match="shieldx:rl:*"))
            if keys:
                self._client.delete(*keys)
        else:
            self._client.delete(f"shieldx:rl:{key}")


class FailClosedRateLimiterProxy:
    """Routes rate-limit checks to the configured backend and enforces fail-closed semantics."""

    def __init__(self) -> None:
        self._backend = self._build_backend()
        self._fallback = InMemoryRateLimiter()

    def _build_backend(self):
        bname = settings.rate_limit_backend
        if bname == "redis":
            if not settings.redis_url:
                raise RuntimeError("REDIS_URL is required when RATE_LIMIT_BACKEND='redis'.")
            return RedisRateLimiter(settings.redis_url)
        if bname == "database":
            return DatabaseRateLimiter()
        if settings.is_production:
            raise RuntimeError("Process-local 'memory' rate limiting is forbidden in production.")
        return InMemoryRateLimiter()

    def reconfigure(self, backend) -> None:
        """Allow explicit backend swapping in tests."""
        self._backend = backend

    @property
    def backend_name(self) -> str:
        return getattr(self._backend, "name", "unknown")

    @property
    def is_shared(self) -> bool:
        return self.backend_name in {"redis", "database"}

    @property
    def status(self) -> dict:
        return {
            "backend": self.backend_name,
            "shared": self.is_shared,
            "fail_closed": bool(settings.rate_limit_fail_closed),
            "production_grade": self.is_shared,
        }

    def ping_startup(self) -> None:
        """Verify shared backend health during startup; fail closed in production."""
        try:
            self._backend.ping()
        except Exception as exc:
            msg = f"Shared rate-limit backend '{self.backend_name}' is unavailable at startup."
            if settings.is_production or settings.rate_limit_fail_closed:
                raise RuntimeError(msg) from exc
            logger.warning("%s Continuing in non-production mode.", msg)

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        try:
            return self._backend.check(key, limit, window_seconds)
        except Exception as exc:
            logger.error("Rate-limit backend '%s' error: %s", self.backend_name, type(exc).__name__)
            if settings.rate_limit_fail_closed or settings.is_production:
                raise RateLimitBackendUnavailable(
                    "Authentication protection service is temporarily unavailable. Please retry shortly."
                ) from exc
            return self._fallback.check(key, limit, window_seconds)

    def reset(self, key: str | None = None) -> None:
        try:
            self._backend.reset(key)
        except Exception:
            if not settings.is_production:
                self._fallback.reset(key)


rate_limiter = FailClosedRateLimiterProxy()
