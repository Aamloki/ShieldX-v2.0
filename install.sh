#!/usr/bin/env bash
set -euo pipefail

echo "========================================================"
echo "  ShieldX v2 — Local Setup & Installer (macOS / Linux)"
echo "========================================================"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "[ERROR] Python 3.11+ not found. Install Python and retry."
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "[1/4] Creating virtual environment (.venv)..."
  "$PYTHON_BIN" -m venv .venv
else
  echo "[1/4] Virtual environment .venv already exists."
fi

echo "[2/4] Installing ShieldX dependencies..."
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r backend/requirements.txt

if [ ! -f ".env" ]; then
  echo "[3/4] Generating local .env with secure random keys (demo mode)..."
  .venv/bin/python - <<'PY'
import secrets
from pathlib import Path
Path('.env').write_text(
    f"SHIELDX_ENV=demo\n"
    f"ENABLE_DEMO_SEED=true\n"
    f"JWT_SECRET_KEY={secrets.token_urlsafe(48)}\n"
    f"STORAGE_ENCRYPTION_KEY={secrets.token_urlsafe(32)}\n"
    f"ALLOWED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000\n"
    f"PADDLE_OCR_ENABLED=false\n"
    f"LOG_LEVEL=INFO\n",
    encoding="utf-8",
)
PY
else
  echo "[3/4] Existing .env found — keeping your configuration."
fi

echo "[4/4] Initializing database and seeding demo cases..."
.venv/bin/python -c "from backend.app.database import init_db; from backend.app.main import _bootstrap_accounts; init_db(); _bootstrap_accounts()"
.venv/bin/python scripts/seed_demo.py

echo ""
echo "========================================================"
echo "  ShieldX v2 installation complete!"
echo "  Run ./start.sh to launch http://127.0.0.1:8000"
echo "========================================================"
