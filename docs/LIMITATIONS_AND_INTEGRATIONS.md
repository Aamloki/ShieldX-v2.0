# ShieldX — Capabilities, Integrations & Limitations

This document maintains a transparent record of what is **implemented**, **heuristic/limited**, **not configured / unavailable**, and **planned** in ShieldX v2.

| Capability | Status | Notes |
| --- | --- | --- |
| Auth, Argon2/PBKDF2, JWT, Session Revocation, Lockout, Rate Limiting | **IMPLEMENTED** | Server-side revocable `user_sessions` table, password recovery tokens (email sent when SMTP configured), Admin user provisioning. |
| Granular RBAC (Admin, Analyst, Reviewer, Auditor) | **IMPLEMENTED** | Enforced on every backend route and case-level read/write helper. Auditors are strictly read-only with masked PII. |
| SHA-256 Hash-Linked Audit Trail & Tamper Detection | **IMPLEMENTED** | Thread-safe monotonic sequence numbers, UTC-normalized SHA-256 chain, before/after state diffs, independent JSONL backup anchors. |
| Document Quality Assessment | **IMPLEMENTED** | Sharpness (Laplacian), brightness, contrast, glare ratio, resolution, skew estimation, actionable retake guidance. |
| Duplicate Document Detection | **IMPLEMENTED** | Exact SHA-256 hash match + 64-bit perceptual dHash Hamming distance match against prior cases. |
| Cross-Document Comparison | **IMPLEMENTED** | Token-order-invariant fuzzy names, multi-format DOB, address/PIN overlap, OCR confusable detection (O/0, I/1, S/5, B/8); distinguishes `MATCH`, `FUZZY_MATCH`, `EXTRACTION_UNCERTAINTY`, `CONTRADICTION`, `UNAVAILABLE`. |
| Evidence-Based Explainable Risk Engine | **IMPLEMENTED** | Explicit `INSUFFICIENT_EVIDENCE` state; missing fields, unavailable services, and failed OCR are never scored as fraud. |
| Case Review Workspace & Immutable Decision History | **IMPLEMENTED** | Side-by-side authenticated document viewer, zoom/rotate, evidence upload, 5 dispositions, override detection, preserved AI baseline. |
| PDF Case Report Generator | **IMPLEMENTED** | Native PDF via ReportLab (`reportlab`), with automatic printable HTML fallback if ReportLab is not installed. |
| PDF Page Rendering | **IMPLEMENTED** | Multi-backend fallback: `pypdfium2` -> `PyMuPDF` -> `pdf2image` + Poppler. |
| Multilingual OCR (English + 10 Indian Languages) | **ENV-DEPENDENT** | Lazy-loaded PaddleOCR, Sarvam Document AI (when `SARVAM_API_KEY` set), or Tesseract (with language packs installed in Dockerfile). Reports `unavailable` honestly if no OCR binary/key is present. |
| Encryption at Rest (AES-256-GCM) | **CONFIG-DEPENDENT** | Active when `STORAGE_ENCRYPTION_KEY` is set and `cryptography` is installed. Honestly reports `plaintext_unconfigured` otherwise. |
| Face Matching & Passive Liveness | **HEURISTIC_ONLY** | Default local backend uses OpenCV Haar + SSIM + passive texture heuristics (**NOT** certified ISO/IEC 30107-3 PAD or ArcFace biometrics). Switch `FACE_PROVIDER=insightface` or `deepface` when installed for validated embedding models. |
| DigiLocker Verification | **NOT_CONFIGURED** | Full OAuth2/PKCE-ready HTTP adapter included; returns `NOT_CONFIGURED` or `PENDING` until official credentials (`DIGILOCKER_CLIENT_ID`, `DIGILOCKER_CLIENT_SECRET`, `DIGILOCKER_API_BASE`) and applicant consent token are supplied. Never fabricates success. |
| NSDL PAN / Parivahan DL / ECI EPIC APIs | **PLANNED** | Adapter stubs documented in `authorized_source_service.py`; require official government agency onboarding. |
| ML Training Governance & Drift Monitoring | **IMPLEMENTED** | Raw leakage-free features (excludes heuristic `risk_score`), `screening_id` deduplication, class-balanced multi-model comparison (RF / ExtraTrees / LogisticRegression), macro/weighted F1, confusion matrix, rollback, z-shift drift monitor. |

## Important Legal & Oversight Statement

ShieldX is a decision-support platform. Automated heuristic scores, OCR extraction uncertainty, missing documents, or unavailable external integrations are **never** conclusive proof of identity, tampering, or wrongdoing. All consequential outcomes must be reviewed and justified by an authorized human officer.
