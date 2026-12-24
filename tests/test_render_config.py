from __future__ import annotations

from pathlib import Path

from backend.app.core.config import normalize_database_url

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_normalize_database_url_for_psycopg_v3():
    assert (
        normalize_database_url("postgres://u:p@host:5432/shieldx")
        == "postgresql+psycopg://u:p@host:5432/shieldx"
    )
    assert (
        normalize_database_url("postgresql://u:p@host:5432/shieldx")
        == "postgresql+psycopg://u:p@host:5432/shieldx"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@host:5432/shieldx")
        == "postgresql+psycopg://u:p@host:5432/shieldx"
    )
    assert (
        normalize_database_url("postgresql+asyncpg://u:p@host:5432/shieldx")
        == "postgresql+asyncpg://u:p@host:5432/shieldx"
    )
    assert normalize_database_url("sqlite:///./shieldx.db") == "sqlite:///./shieldx.db"
    assert normalize_database_url("  ") == ""
    assert normalize_database_url(None) == ""


def test_render_yaml_has_postgres_persistent_disk_and_no_hardcoded_secrets():
    text = (REPO_ROOT / "render.yaml").read_text(encoding="utf-8")

    # Managed PostgreSQL + auto-wiring
    assert "databases:" in text
    assert "name: shieldx-db" in text
    assert "fromDatabase:" in text
    assert "property: connectionString" in text

    # Persistent disk mounted at /data and runtime dirs wired
    assert "mountPath: /data" in text
    assert "value: /data/storage" in text
    assert "value: /data/models" in text
    assert "value: /data/backups" in text

    # Production hardening preserved (no demo seed, no hardcoded secrets)
    assert "value: production" in text
    assert 'value: "false"' in text
    assert "ENABLE_DEMO_SEED" in text
    assert "RATE_LIMIT_BACKEND" in text
    assert "value: database" in text
    assert "sync: false" in text
    for bad_marker in ("replace_with", "changeme", "Admin1234!", "secret123"):
        assert bad_marker.lower() not in text.lower()


def test_dockerfile_respects_render_port_and_runs_non_root():
    df = (REPO_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert "USER shieldx" in df
    assert "${PORT:-8000}" in df
    assert "/data/storage" in df
    assert "/data/models" in df
    assert "/data/backups" in df
