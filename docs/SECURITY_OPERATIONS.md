# ShieldX 2.0 — Security Operations & Production Hardening Guide

## 1. Server-Side Idle Session Timeout
- Sessions are backed by the `user_sessions` table and bound to each JWT's `jti`.
- Every protected API request verifies:
  1. Valid JWT signature and required claims (`sub`, `role`, `jti`).
  2. Active user account (`users.is_active == True`).
  3. Existing, unrevoked `user_sessions` row.
  4. Absolute lifetime (`expires_at`, capped by `SESSION_MAX_HOURS`).
  5. Idle inactivity deadline (`last_seen_at + session_timeout_minutes`).
- **Passive polling exclusion:** Background requests sending `X-Background-Poll: 1` and read-only polling routes (`/api/v1/notifications`, `/api/v1/health`, `/api/v1/auth/sessions`, `/api/v1/dashboard/stats`, `/api/v1/analytics/operational`, `/api/v1/audit/verify`) validate session expiry but **never** extend `last_seen_at`.
- **Privilege parity:** Administrator, Analyst, Reviewer, and Auditor accounts share the exact same enforcement.
- **Role/password changes & logout:** Logout, password reset, account deactivation, or Administrator role/password changes immediately revoke active sessions.

## 2. Mandatory Document Encryption in Production
- Production (`SHIELDX_ENV=production`) **fails closed at startup** if:
  - `STORAGE_ENCRYPTION_KEY` is missing, shorter than 32 chars (unless valid base64-encoded 32 bytes), low-entropy, or contains placeholder text.
  - The `cryptography` (AES-256-GCM) package is unavailable.
- Files are stored in versioned **`SXENC2`** envelopes (`SXENC2:<8-byte key_id>:<12-byte nonce>:<ciphertext+tag>`) bound to the relative path via AES-GCM AAD.
- **Generate a strong key:**
  ```bash
  python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
  ```
- **Key rotation (zero downtime):**
  1. Back up the database and `STORAGE_DIR` to encrypted offline storage.
  2. Move the old key into `STORAGE_ENCRYPTION_PREVIOUS_KEYS` (comma-separated).
  3. Set the new key in `STORAGE_ENCRYPTION_KEY` and restart.
  4. Run `python scripts/rotate_key.py` to atomically re-encrypt existing documents and previews under the new key ID.
  5. Confirm authorized users can open older & newer cases, then remove the retired key from `STORAGE_ENCRYPTION_PREVIOUS_KEYS`.
- Key material is never logged, returned by APIs, included in error messages, or packaged into installable archives.

## 3. Shared, Production-Grade Rate Limiting
- **Allowed production backends:**
  - `RATE_LIMIT_BACKEND=redis` (with `REDIS_URL=redis://...` and `redis` Python package) — recommended for multi-instance horizontal scaling.
  - `RATE_LIMIT_BACKEND=database` (default in production) — shared `rate_limit_events` SQL table across workers/instances sharing PostgreSQL.
- `RATE_LIMIT_BACKEND=memory` is **forbidden in production** and causes startup failure.
- **Fail-closed policy:** If the shared backend becomes unavailable in production (`RATE_LIMIT_FAIL_CLOSED=true`), protected auth/upload endpoints return **`HTTP 503 Service Unavailable`** with `Retry-After: 30` instead of silently bypassing throttling.
- **DoS-resistant throttling:** Login combines source IP (`3x`), `(IP, username)` pair (`1x`), and a higher soft global account threshold (`4x`), returning `HTTP 429` with `Retry-After` without revealing whether an account exists. Password-reset request and confirm endpoints are both throttled.

## 4. Production Account Provisioning (No Demo Accounts)
- Production **rejects** `ENABLE_DEMO_SEED=true` at startup.
- Automatic seeding of default accounts or predictable passwords is **impossible** in production.
- Provision the first Administrator explicitly using one of:
  - `python scripts/create_admin.py` (recommended interactive CLI), **or**
  - Setting `BOOTSTRAP_ADMIN_USERNAME` + strong `BOOTSTRAP_ADMIN_PASSWORD` (>= 12 chars, 3+ char classes, not matching known defaults) for first boot (`must_change_password` is enabled automatically in production).
- Remove `BOOTSTRAP_ADMIN_PASSWORD` from the environment after initial provisioning.

## 5. Overall HTTP Request-Size Limit (Application & Reverse Proxy)
- `MAX_REQUEST_MB` (default `25`) limits the **entire HTTP request body** (including multipart boundaries, form fields, and multiple uploaded files) via the pure ASGI `RequestSizeLimitMiddleware` before FastAPI parses multipart bodies, runs OCR, or stores files.
- `MAX_UPLOAD_MB` (default `10`) remains enforced independently per individual file.
- Oversized requests return **`HTTP 413`**; malformed or negative `Content-Length` headers return **`HTTP 400`**.
- Chunked requests without `Content-Length` are counted chunk-by-chunk as received and aborted with `HTTP 413` before buffering unbounded bodies in memory.
- At the reverse-proxy layer, configure `client_max_body_size 25m;` (see [`deploy/nginx.conf.example`](../deploy/nginx.conf.example)).

## 6. Clean Distributable Packaging & Artefact Exclusion
- Build distributable archives exclusively with:
  ```bash
  python scripts/build_dist.py
  ```
- The script excludes actual `.env` files, SQLite/DB files and journals (`*.db*`, `*.sqlite*`), backups, audit exports (`audit_backup_*.jsonl`, `*.manifest.json`, `latest_anchor.json`), uploaded documents, previews, logs, keys/certs, generated ML models, virtualenvs, and caches.
- It inspects every entry in the generated ZIP and aborts with a non-zero exit code if any forbidden pattern appears.

## 7. Audit-Log Integrity & Tamper-Evident Limitations
- Audit events are **SHA-256 hash-linked** with monotonic sequence numbers (`sequence_no`), actor attribution, timestamps, and before/after state snapshots.
- Optional strengthening controls:
  - `AUDIT_HMAC_KEY`: separate signing secret (independent of DB credentials and `JWT_SECRET_KEY`) used to HMAC-SHA256 sign backup anchor manifests.
  - `AUDIT_ANCHOR_DIR`: optional separate directory (e.g., append-only or separately mounted volume) to mirror anchor manifests outside `BACKUPS_DIR`.
  - `AUDIT_EXTERNAL_ANCHOR_URL`: optional external anchor endpoint; **when not configured, the API and UI explicitly report `UNAVAILABLE`**.
- **What these controls CAN detect:** altered rows (`HASH_MISMATCH`), broken chain links (`BROKEN_CHAIN_LINK`), deleted rows / gaps (`SEQUENCE_GAP`), corrupted backup JSONL files, invalid HMAC manifest signatures, and missing/altered anchored head events.
- **What these controls CANNOT guarantee alone:** Without an independently administered external WORM / append-only storage service, an attacker with full write access to **both** the database and the local backup/anchor directory (and `AUDIT_HMAC_KEY` if set) could rewrite history and regenerate matching hashes. Do not describe the local hash chain as unconditionally "tamper-proof."
