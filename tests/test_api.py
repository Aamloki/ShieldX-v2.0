from __future__ import annotations

import io

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from backend.app.audit import AuditLog
from backend.app.audit_verify import verify_audit_chain_db
from backend.app.core.security import hash_password
from backend.app.database import SessionLocal, init_db
from backend.app.main import app
from backend.app.models import User
from backend.app.rbac import Role


def _ensure_users():
    init_db()
    db = SessionLocal()
    try:
        accounts = [
            ("test_admin", "admin@test.local", "Test Admin", Role.ADMINISTRATOR.value, "AdminPass123!"),
            ("test_analyst", "analyst@test.local", "Test Analyst", Role.ANALYST.value, "AnalystPass123!"),
            ("test_reviewer", "reviewer@test.local", "Test Reviewer", Role.REVIEWER.value, "ReviewerPass123!"),
            ("test_auditor", "auditor@test.local", "Test Auditor", Role.AUDITOR.value, "AuditorPass123!"),
        ]
        for u, e, n, r, pw in accounts:
            if not db.query(User).filter(User.username == u).first():
                db.add(User(username=u, email=e, name=n, role=r, password_hash=hash_password(pw), is_active=True))
        db.commit()
    finally:
        db.close()


def _login(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _png_bytes(text: str = "AARAV SHARMA") -> bytes:
    im = Image.new("RGB", (640, 400), (242, 245, 248))
    d = ImageDraw.Draw(im)
    d.rectangle([16, 16, 624, 384], outline=(20, 40, 70), width=3)
    d.text((40, 80), text, fill=(15, 25, 40))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_full_e2e_screening_review_rbac_audit_and_report():
    _ensure_users()
    with TestClient(app) as client:
        # 1. Health endpoints aligned
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/health").status_code == 200

        # 2. Unauthenticated access blocked
        assert client.get("/api/v1/cases").status_code == 401
        assert client.get("/api/v1/dashboard/stats").status_code == 401

        admin_h = _login(client, "test_admin", "AdminPass123!")
        analyst_h = _login(client, "test_analyst", "AnalystPass123!")
        reviewer_h = _login(client, "test_reviewer", "ReviewerPass123!")
        auditor_h = _login(client, "test_auditor", "AuditorPass123!")

        # 3. Magic-byte validation rejects disguised executable/text as PNG
        bad = client.post(
            "/api/v1/verify/document",
            headers=analyst_h,
            files={"document": ("fake.png", b"NOT_A_REAL_PNG_FILE", "image/png")},
            data={"document_type": "PAN Card", "consent_recorded": "true"},
        )
        assert bad.status_code == 400

        # 4. Consent enforcement works server-side
        no_consent = client.post(
            "/api/v1/verify/document",
            headers=analyst_h,
            files={"document": ("id.png", _png_bytes(), "image/png")},
            data={"document_type": "PAN Card", "consent_recorded": "false"},
        )
        assert no_consent.status_code == 400

        # 5. Analyst creates a real screening
        resp = client.post(
            "/api/v1/verify/document",
            headers=analyst_h,
            files={"document": ("id.png", _png_bytes("TEST APPLICANT ONE"), "image/png")},
            data={
                "document_type": "Aadhaar Card",
                "applicant_name": "Aarav Sharma",
                "applicant_id_number": "987654321098",
                "ocr_language": "hin+eng",
                "consent_recorded": "true",
            },
        )
        assert resp.status_code == 200, resp.text
        created = resp.json()
        case_id = created["request_id"]
        assert created["authorized_source"]["verified"] is False
        assert created["authorized_source"]["status"] == "NOT_CONFIGURED"

        # 6. Duplicate detection triggers on exact resubmission
        dup_resp = client.post(
            "/api/v1/verify/document",
            headers=analyst_h,
            files={"document": ("id_dup.png", _png_bytes("TEST APPLICANT ONE"), "image/png")},
            data={"document_type": "Aadhaar Card", "applicant_name": "Aarav Sharma", "consent_recorded": "true"},
        )
        assert dup_resp.status_code == 200
        assert dup_resp.json()["is_duplicate_flagged"] is True

        # 7. RBAC enforcement across all 4 roles
        assert client.post("/api/v1/verify/document", headers=reviewer_h, files={"document": ("x.png", _png_bytes(), "image/png")}).status_code == 403
        assert client.post("/api/v1/verify/document", headers=auditor_h, files={"document": ("x.png", _png_bytes(), "image/png")}).status_code == 403
        assert client.post(f"/api/v1/cases/{case_id}/decisions", headers=analyst_h, json={"status": "VERIFIED", "justification": "Analyst cannot approve"}).status_code == 403
        assert client.post(f"/api/v1/cases/{case_id}/decisions", headers=auditor_h, json={"status": "VERIFIED", "justification": "Auditor is read-only"}).status_code == 403
        assert client.get("/api/v1/audit/logs", headers=reviewer_h).status_code == 403
        assert client.get("/api/v1/audit/logs", headers=analyst_h).status_code == 403
        assert client.get("/api/v1/audit/logs", headers=auditor_h).status_code == 200

        # 8. Auditor receives masked PII
        aud_detail = client.get(f"/api/v1/cases/{case_id}", headers=auditor_h)
        assert aud_detail.status_code == 200
        assert aud_detail.json()["pii_masked"] is True
        assert aud_detail.json()["applicant_name"] != "Aarav Sharma"

        # 9. Reviewer records immutable decisions (justification required for Reject/Escalate)
        short_rej = client.post(f"/api/v1/cases/{case_id}/decisions", headers=reviewer_h, json={"status": "REJECTED", "justification": "short"})
        assert short_rej.status_code == 400

        ok_dec = client.post(
            f"/api/v1/cases/{case_id}/decisions",
            headers=reviewer_h,
            json={"status": "FURTHER_VERIFICATION_REQUIRED", "justification": "Requested clearer scan with visible watermark."},
        )
        assert ok_dec.status_code == 200
        ok_dec2 = client.post(
            f"/api/v1/cases/{case_id}/decisions",
            headers=reviewer_h,
            json={"status": "VERIFIED", "justification": "Secondary documentation confirmed applicant identity."},
        )
        assert ok_dec2.status_code == 200

        detail = client.get(f"/api/v1/cases/{case_id}", headers=reviewer_h).json()
        assert len(detail["decisions"]) >= 3  # AI_INITIAL + 2 human decisions preserved

        # 10. Report generation returns valid PDF or HTML fallback
        rep = client.get(f"/api/v1/cases/{case_id}/report.pdf", headers=reviewer_h)
        assert rep.status_code == 200
        assert ("application/pdf" in rep.headers["content-type"]) or ("text/html" in rep.headers["content-type"])

        # 11. Dashboard stats & operational analytics accurate
        stats = client.get("/api/v1/dashboard/stats?range=30d", headers=reviewer_h).json()
        assert stats["total"] >= 2
        assert stats["verified_identities"] >= 1
        assert stats["duplicate_flagged"] >= 1

        analytics = client.get("/api/v1/analytics/operational?range=30d", headers=auditor_h).json()
        assert "fairness_notice" in analytics

        # 12. Audit chain integrity verification & independent backup anchor
        backup = client.post("/api/v1/audit/backup", headers=admin_h)
        assert backup.status_code == 200
        ver = client.get("/api/v1/audit/verify", headers=auditor_h)
        assert ver.status_code == 200
        assert ver.json()["valid"] is True
        assert ver.json()["overall_status"] == "PASS"

        # 13. Tamper detection catches modified audit row!
        db = SessionLocal()
        try:
            first_row = db.query(AuditLog).order_by(AuditLog.id.asc()).first()
            original_details = first_row.details
            first_row.details = "TAMPERED_DATA"
            db.commit()
            tampered_report = verify_audit_chain_db(db)
            assert tampered_report["valid"] is False
            assert tampered_report["overall_status"] == "FAIL"
            # Restore row so subsequent tests stay clean
            first_row.details = original_details
            db.commit()
        finally:
            db.close()

        # 14. Settings & capabilities endpoints respond honestly
        caps = client.get("/api/v1/system/capabilities", headers=admin_h)
        assert caps.status_code == 200
        assert any(c["name"].startswith("DigiLocker") and c["status"] == "NOT_CONFIGURED" for c in caps.json()["capabilities"])
