"""Build a clean, distributable ShieldX ZIP archive free of sensitive runtime artefacts.

Usage:
    python scripts/build_dist.py
    python scripts/build_dist.py --output dist/ShieldX-v2-updated.zip
"""
from __future__ import annotations

import argparse
import fnmatch
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_PREFIX = "ShieldX-v2"

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    ".vscode",
    ".idea",
    "dist",
    "backups",
    "storage",
    "uploads",
    "previews",
    "logs",
    "reports",
    "private",
    "tmp",
    "temp",
    "secrets",
}

EXCLUDED_FILE_PATTERNS = (
    "*.db",
    "*.db-wal",
    "*.db-shm",
    "*.db-journal",
    "*.sqlite",
    "*.sqlite3",
    "*.sqlite-wal",
    "*.sqlite-shm",
    "*.sqlite-journal",
    "*.dump",
    "*.bak",
    "*.backup",
    "*.old",
    "*.log",
    "*.tmp",
    "*.swp",
    "*.swo",
    "*.pyc",
    "*.pyo",
    "*.joblib",
    "*.pkl",
    "*.pickle",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.jks",
    "*.audit",
    "audit_backup_*.jsonl",
    "audit_backup_*.manifest.json",
    "latest_anchor.json",
    "*.zip",
    ".DS_Store",
    "Thumbs.db",
)


def is_excluded(rel_path: Path) -> bool:
    parts = rel_path.parts
    if not parts:
        return True

    # Exclude runtime/internal directories anywhere in the path
    for part in parts[:-1]:
        if part in EXCLUDED_DIRS:
            return True

    name = parts[-1]
    low = name.lower()

    # Allow *.example environment templates, exclude actual .env files
    if low == ".env" or (low.startswith(".env.") and not low.endswith(".example")):
        return True

    for pat in EXCLUDED_FILE_PATTERNS:
        if fnmatch.fnmatch(low, pat.lower()):
            return True

    return False


def verify_archive(zip_path: Path) -> list[str]:
    """Inspect every archive entry and return any forbidden paths."""
    violations: list[str] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.namelist():
            if member.endswith("/"):
                continue
            rel = Path(member)
            if rel.parts and rel.parts[0] == ARCHIVE_PREFIX:
                rel = Path(*rel.parts[1:])
            if is_excluded(rel):
                violations.append(member)
    return violations


def build_dist(output_path: Path) -> tuple[int, list[str]]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    included: list[str] = []

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in sorted(REPO_ROOT.rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(REPO_ROOT)
            if is_excluded(rel):
                continue
            arcname = f"{ARCHIVE_PREFIX}/{rel.as_posix()}"
            zf.write(item, arcname=arcname)
            included.append(arcname)

    violations = verify_archive(output_path)
    if violations:
        output_path.unlink(missing_ok=True)
        raise RuntimeError(
            "Packaging aborted: forbidden sensitive artefacts detected in archive:\n  "
            + "\n  ".join(violations)
        )
    return len(included), included


def main() -> int:
    parser = argparse.ArgumentParser(description="Build clean distributable ShieldX ZIP archive.")
    parser.add_argument(
        "--output",
        default=str(REPO_ROOT / "dist" / "ShieldX-v2-updated.zip"),
        help="Destination ZIP path.",
    )
    args = parser.parse_args()
    out = Path(args.output).resolve()
    count, _ = build_dist(out)
    print(f"Built {out} with {count} clean files (0 sensitive artefacts).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
