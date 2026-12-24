# ShieldX 2.0 — Render Deployment Guide

This blueprint deploys ShieldX 2.0 as a single Docker Web Service (FastAPI API + static frontend) backed by a managed Render PostgreSQL database and a Persistent Disk mounted at `/data`.

## 1. What `render.yaml` Provisions
- **Web Service (`shieldx`):** Docker runtime using [`backend/Dockerfile`](../backend/Dockerfile), health check at `/api/v1/health`.
- **PostgreSQL (`shieldx-db`):** Managed database (`plan: starter`). `DATABASE_URL` is wired automatically; `postgres://` and `postgresql://` URLs are normalized to `postgresql+psycopg://` for `psycopg` v3 in `backend/app/core/config.py`.
- **Persistent Disk (`shieldx-data`):** Mounted at `/data` (`10 GB`). Stores:
  - `STORAGE_DIR=/data/storage` (AES-256-GCM encrypted documents & previews)
  - `MODELS_DIR=/data/models` (validated ML artifacts)
  - `BACKUPS_DIR=/data/backups` (local checksummed audit JSONL backup anchors)
- **Non-root execution:** The container runs as `USER shieldx` and honors Render's dynamic `PORT` environment variable (default `8000`).

> **Note:** On Render, Persistent Disks require a paid Web Service plan (not available on the free tier). Also confirm in Render logs that the non-root `shieldx` user can write to `/data/storage`, `/data/models`, and `/data/backups` on first boot.

## 2. Required Environment Variables (Set in Render Dashboard)
Production startup fails closed if any mandatory setting is missing or weak:

| Variable | How to generate / set |
| --- | --- |
| `JWT_SECRET_KEY` | `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `STORAGE_ENCRYPTION_KEY` | `python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"` |
| `ALLOWED_ORIGINS` | Your Render HTTPS URL, e.g. `https://<your-service>.onrender.com` (no trailing slash) |

`ENABLE_DEMO_SEED` is locked to `"false"`. `RATE_LIMIT_BACKEND=database` and `RATE_LIMIT_FAIL_CLOSED=true` use the shared PostgreSQL `rate_limit_events` table automatically.

## 3. First Administrator Provisioning
Automatic demo account seeding is **blocked** in `SHIELDX_ENV=production`. Provision the first Administrator using **one** of these methods:

### Option A — First-boot environment variables
Set in Render Dashboard before the first deploy:
- `BOOTSTRAP_ADMIN_USERNAME` (e.g., your chosen admin username)
- `BOOTSTRAP_ADMIN_PASSWORD` (≥12 chars, at least 3 of: uppercase, lowercase, digits, symbols; never a known default)
- `BOOTSTRAP_ADMIN_EMAIL` (admin email address)

After signing in and confirming access, **remove `BOOTSTRAP_ADMIN_PASSWORD`** from Render's environment variables. (`must_change_password` is enabled automatically in production.)

### Option B — Render Shell (after deploy)
Open the service Shell in Render Dashboard and run:
```bash
python scripts/create_admin.py
```

## 4. Optional External Configuration
- **External audit integrity:** `AUDIT_HMAC_KEY`, `AUDIT_ANCHOR_DIR`, `AUDIT_EXTERNAL_ANCHOR_URL` (until configured, external immutable anchoring is honestly reported as `UNAVAILABLE`).
- **DigiLocker verification:** `DIGILOCKER_CLIENT_ID`, `DIGILOCKER_CLIENT_SECRET`, `DIGILOCKER_API_BASE`, `DIGILOCKER_REDIRECT_URI` (until configured, status reports `NOT_CONFIGURED`).
- **OCR cloud fallback:** `SARVAM_API_KEY` (Tesseract + Indic language packs and Poppler are already installed inside the Docker image).
- **Redis rate limiting (optional for horizontal scaling):** Set `RATE_LIMIT_BACKEND=redis`, `REDIS_URL`, and install `redis` in `backend/requirements.txt`.

## 5. Backups & Key Rotation
- Back up both the Render PostgreSQL database (`shieldx-db`) and the `/data` Persistent Disk regularly.
- To rotate `STORAGE_ENCRYPTION_KEY` without losing access to older documents, move the old key into `STORAGE_ENCRYPTION_PREVIOUS_KEYS`, set the new key in `STORAGE_ENCRYPTION_KEY`, redeploy, and run `python scripts/rotate_key.py` from the Render Shell.
