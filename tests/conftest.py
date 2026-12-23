from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

# Configure isolated test environment BEFORE importing ShieldX modules
_tmp = tempfile.mkdtemp(prefix="shieldx_pytest_")
os.environ["SHIELDX_ENV"] = "test"
os.environ["JWT_SECRET_KEY"] = "pytest_strong_secret_key_minimum_32_characters_long!"
os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp) / 'test.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(Path(_tmp) / "storage")
os.environ["MODELS_DIR"] = str(Path(_tmp) / "models")
os.environ["BACKUPS_DIR"] = str(Path(_tmp) / "backups")
os.environ["STORAGE_ENCRYPTION_KEY"] = "test_aes256_gcm_key_material_for_pytest_runs"
os.environ["PADDLE_OCR_ENABLED"] = "false"


@pytest.fixture(scope="session")
def test_tmp_dir() -> Path:
    return Path(_tmp)
