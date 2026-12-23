@echo off
setlocal enabledelayedexpansion
title ShieldX v2 — Installer

echo ========================================================
echo   ShieldX v2 — Local Setup ^& Installer (Windows)
echo ========================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python 3.11+ was not found on PATH.
    echo Please install Python 3.11 or 3.12 from https://www.python.org/downloads/
    echo Make sure to check "Add python.exe to PATH".
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating virtual environment ^(.venv^)...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Virtual environment .venv already exists.
)

echo [2/4] Installing ShieldX dependencies...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed. Check your internet connection.
    pause
    exit /b 1
)

if not exist ".env" (
    echo [3/4] Generating local .env with secure random keys ^(demo mode^)...
    .venv\Scripts\python.exe -c "import secrets; from pathlib import Path; Path('.env').write_text(f'SHIELDX_ENV=demo\nENABLE_DEMO_SEED=true\nJWT_SECRET_KEY={secrets.token_urlsafe(48)}\nSTORAGE_ENCRYPTION_KEY={secrets.token_urlsafe(32)}\nALLOWED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000\nPADDLE_OCR_ENABLED=false\nLOG_LEVEL=INFO\n', encoding='utf-8')"
) else (
    echo [3/4] Existing .env found — keeping your configuration.
)

echo [4/4] Initializing database and seeding demo evaluation cases...
.venv\Scripts\python.exe -c "from backend.app.database import init_db; from backend.app.main import _bootstrap_accounts; init_db(); _bootstrap_accounts()"
.venv\Scripts\python.exe scripts\seed_demo.py

echo.
echo ========================================================
echo   ShieldX v2 installation complete!
echo   Run start.bat to launch http://127.0.0.1:8000
echo.
echo   Demo accounts:
echo     admin    / Admin1234!
echo     analyst  / Analyst1234!
echo     reviewer / Reviewer1234!
echo     auditor  / Auditor1234!
echo ========================================================
pause
