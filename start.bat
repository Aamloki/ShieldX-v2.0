@echo off
title ShieldX v2 — Running Server

if not exist ".venv\Scripts\python.exe" (
    echo [INFO] First run detected — launching install.bat first...
    call install.bat
    if errorlevel 1 exit /b 1
)

echo Starting ShieldX v2 at http://127.0.0.1:8000 ...
start "" cmd /c "timeout /t 3 /nobreak >nul && start http://127.0.0.1:8000"
.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
