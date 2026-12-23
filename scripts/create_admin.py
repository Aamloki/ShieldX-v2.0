"""Provision an Administrator account safely from CLI."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.core.security import hash_password, validate_password_strength  # noqa: E402
from backend.app.database import SessionLocal, init_db  # noqa: E402
from backend.app.models import User  # noqa: E402
from backend.app.rbac import Role  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a ShieldX Administrator account.")
    parser.add_argument("--username", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Platform Administrator")
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    ok, err = validate_password_strength(args.password)
    if not ok:
        print(f"ERROR: {err}")
        return 1

    init_db()
    db = SessionLocal()
    try:
        if db.query(User).filter(User.username == args.username).first():
            print(f"User '{args.username}' already exists.")
            return 0
        user = User(
            username=args.username.strip(),
            email=args.email.strip().lower(),
            name=args.name.strip(),
            role=Role.ADMINISTRATOR.value,
            password_hash=hash_password(args.password),
            is_active=True,
            created_by="cli_create_admin",
        )
        db.add(user)
        db.commit()
        print(f"Created Administrator account: {user.username}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
