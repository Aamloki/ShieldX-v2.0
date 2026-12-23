# ShieldX v2 — Identity Intelligence & Document Verification Platform

ShieldX is a government-oriented, evidence-based AI identity intelligence, multilingual document verification, case management, and tamper-evident audit platform. It preserves a lightweight, auditable architecture (**FastAPI + SQLAlchemy + SQLite/PostgreSQL + vanilla HTML/CSS/JS SPA**) with zero fragile frontend build steps.

> **Governance Principle:** Every consequential screening outcome remains explainable, auditable, and subject to authorized human oversight. Missing fields, unavailable integrations, and extraction uncertainty are **never** automatically treated as evidence of fraud.

## Key Capabilities

- **Document Intelligence Engine:** Multi-backend PDF rendering (`pypdfium2` / `PyMuPDF` / `pdf2image`+Poppler), EXIF orientation, deskew, CLAHE contrast enhancement, document quality scoring, SHA-256 + perceptual dHash duplicate detection, multilingual Indian-language OCR (lazy-loaded PaddleOCR, Sarvam AI, Tesseract), **field-level OCR confidence scores**, Verhoeff/PAN/Passport-MRZ/EPIC/DL validation, and intelligent cross-document comparison distinguishing genuine contradictions from OCR uncertainty.
- **Evidence-Based Risk Engine:** Individual factor cards with severity, confidence, evidence references, and recommended next steps; explicit **`INSUFFICIENT_EVIDENCE`** classification.
- **Case Review Workspace:** Side-by-side authenticated document viewer (zoom/rotate), extracted fields, cross-document comparison matrix, evidence attachments, 5 immutable human dispositions (`VERIFIED`, `FURTHER_VERIFICATION_REQUIRED`, `ESCALATED`, `REJECTED`, `UNABLE_TO_DETERMINE`), override detection, and complete decision history.
- **PDF Case Report Generator:** Professionally formatted ReportLab PDF exports (with printable HTML fallback) containing applicant info (masking-aware), document fingerprints, comparisons, provenance, risk factors, decisions, and audit references.
- **Security, RBAC & Privacy:** Argon2id password hashing (PBKDF2 fallback), revocable server-side sessions, account lockout, sliding-window rate limiting, password recovery flow, granular RBAC (`Administrator`, `Analyst`, `Reviewer`, `Auditor` strictly read-only with masked PII), AES-256-GCM encryption at rest (when `STORAGE_ENCRYPTION_KEY` is configured), PII masking, configurable retention policies, and right-to-erasure anonymization.
- **Tamper-Evident Audit System:** Thread-safe SHA-256 hash-linked audit trail with monotonic sequence numbers, UTC normalization, before/after state diffs, integrity verification API, and independent JSONL backup anchors.
- **ML Governance Pipeline:** Leakage-free raw features (excludes heuristic `risk_score`), `screening_id` deduplication, dataset versioning & SHA-256 fingerprint, class-balanced multi-model comparison, confusion matrix, macro/weighted F1, controlled activation/rollback, and z-shift drift monitoring.
- **Authorized-Source Framework:** Pluggable DigiLocker adapter (strictly truthful — never fakes verification without an authenticated HTTP response) plus planned NSDL PAN, Parivahan DL, and ECI EPIC adapters.

See [docs/LIMITATIONS_AND_INTEGRATIONS.md](docs/LIMITATIONS_AND_INTEGRATIONS.md) for the exact status of implemented, heuristic, unconfigured, and planned features.

## Quick Start (Local Development)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
copy .env.development.example .env
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

- Web Console: `http://127.0.0.1:8000`
- OpenAPI Docs (disabled in production): `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health`

In `development` or `demo` environments only, default evaluation accounts are bootstrapped on first boot (`admin` / `Admin1234!`, `analyst` / `Analyst1234!`, `reviewer` / `Reviewer1234!`, `auditor` / `Auditor1234!`). **Never seeded in production.**

To seed clearly-tagged demo cases:
```powershell
python scripts/seed_demo.py
```

## Production Deployment (Docker Compose)

```bash
cp .env.production.example .env.production
# Fill DATABASE_URL, JWT_SECRET_KEY, STORAGE_ENCRYPTION_KEY, ALLOWED_ORIGINS, POSTGRES_*
docker compose -f docker-compose.prod.yml --env-file .env.production up --build -d
```

Place behind a TLS-terminating reverse proxy (Nginx / Caddy / Cloud Load Balancer).

## Utility Scripts

- `python scripts/create_admin.py --username <user> --email <email> --password <strong_pw>` — Provision an Administrator account.
- `python scripts/seed_demo.py` — Seed synthetic `DEMO:`-tagged cases (refuses to run in production).
- `python scripts/backup.py` — Create independent audit JSONL snapshot (+ SQLite copy when applicable).
- `python scripts/restore.py <manifest_path>` — Verify backup checksum integrity.
- `python -m backend.app.audit_verify` — Run CLI hash-chain & anchor tamper check.

## Automated Tests

```powershell
pytest -v
```
