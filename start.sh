#!/usr/bin/env bash
set -euo pipefail

if [ ! -x ".venv/bin/python" ]; then
  echo "[INFO] First run detected — running ./install.sh first..."
  ./install.sh
fi

echo "Starting ShieldX v2 at http://127.0.0.1:8000 ..."
exec .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
