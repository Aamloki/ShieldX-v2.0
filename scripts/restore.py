"""Verify integrity of an audit backup JSONL file against its manifest SHA-256."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify ShieldX audit backup checksum.")
    parser.add_argument("manifest", help="Path to audit_backup_*.manifest.json")
    args = parser.parse_args()

    mp = Path(args.manifest)
    if not mp.exists():
        print(f"Manifest not found: {mp}")
        return 1
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    data_file = mp.parent / manifest["backup_file"]
    if not data_file.exists():
        print(f"Backup data file missing: {data_file}")
        return 1
    actual = hashlib.sha256(data_file.read_bytes()).hexdigest()
    expected = manifest["backup_file_sha256"]
    if actual != expected:
        print(f"FAIL: checksum mismatch! expected={expected} actual={actual}")
        return 1
    print(f"PASS: backup {manifest['backup_id']} verified ({manifest['event_count']} events).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
