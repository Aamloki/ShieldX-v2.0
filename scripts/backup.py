"""Create a full ShieldX backup (audit JSONL snapshot + SQLite DB copy when applicable)."""
from __future__ import annotations

import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.audit_service import create_audit_backup  # noqa: E402
from backend.app.core.config import settings  # noqa: E402
from backend.app.database import SessionLocal, init_db, is_sqlite  # noqa: E402


def main() -> int:
    init_db()
    db = SessionLocal()
    try:
        manifest = create_audit_backup(db)
        print(f"Audit backup created: {manifest['backup_file']} ({manifest['event_count']} events)")

        if is_sqlite:
            db_path = Path(settings.database_url.replace("sqlite:///", ""))
            if db_path.exists():
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                dest_dir = settings.backups_dir / "db"
                dest_dir.mkdir(parents=True, exist_ok=True)
                dest = dest_dir / f"shieldx_db_{stamp}.sqlite3"
                shutil.copy2(db_path, dest)
                print(f"SQLite backup created: {dest}")
        else:
            print("PostgreSQL detected: run `pg_dump $DATABASE_URL` alongside this audit snapshot.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
