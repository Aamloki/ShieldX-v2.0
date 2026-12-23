# ShieldX v2 — Installation Guide

Extract `ShieldX-v2-installable.zip` anywhere on your computer, then choose **any** installation option below:

## Option 1: One-Click Install on Windows (Recommended)
1. Double-click **`install.bat`** (creates `.venv`, installs dependencies, generates strong local JWT + AES-256-GCM keys in `.env`, initializes the database, and seeds demo cases).
2. Double-click **`start.bat`** to start ShieldX and open **http://127.0.0.1:8000** automatically.

## Option 2: macOS / Linux
```bash
chmod +x install.sh start.sh
./install.sh
./start.sh
```

## Option 3: Install as a Python Package (`pyproject.toml`)
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install .
shieldx-server
```
Additional CLI command installed with the package:
- `shieldx-verify-audit` — Verify SHA-256 audit hash-chain & backup anchor integrity.

## Option 4: Docker Compose (with PostgreSQL)
```bash
docker compose up --build
```
For production deployment:
```bash
cp .env.production.example .env.production
# Fill strong secrets in .env.production
docker compose -f docker-compose.prod.yml --env-file .env.production up --build -d
```

## Default Demo Accounts (Demo / Development mode only — never seeded in production)
| Role | Username | Password |
| --- | --- | --- |
| Administrator | `admin` | `Admin1234!` |
| Analyst | `analyst` | `Analyst1234!` |
| Reviewer | `reviewer` | `Reviewer1234!` |
| Auditor (read-only, masked PII) | `auditor` | `Auditor1234!` |

## Run Automated Tests
```bash
pytest -v
```
