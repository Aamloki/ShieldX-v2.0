"""Console entry points for installed ShieldX package."""
from __future__ import annotations

import os


def run_server() -> None:
    import uvicorn

    host = os.getenv("SHIELDX_HOST", "127.0.0.1")
    port = int(os.getenv("SHIELDX_PORT", "8000"))
    reload_flag = os.getenv("SHIELDX_ENV", "development").lower() == "development"
    uvicorn.run("backend.app.main:app", host=host, port=port, reload=reload_flag)


def verify_audit_cli() -> None:
    from .audit_verify import verify_audit_chain

    raise SystemExit(0 if verify_audit_chain() else 1)
