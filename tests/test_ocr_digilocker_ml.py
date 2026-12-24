from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient

from backend.app.audit import AuditLog
from backend.app.core.config import settings
from backend.app.core.rate_limit import rate_limiter
from backend.app.core.security import hash_password
from backend.app.database import SessionLocal, init_db
from backend.app.main import app
from backend.app.models import ModelVersion, Screening, User
from backend.app.rbac import Role
from backend.app.services import authorized_source_service as auth_src_mod
from backend.app.services.authorized_source_service import (
    DigiLockerAdapter,
    STATUS_CONNECTION_FAILED,
    STATUS_MISMATCH,
    STATUS_NOT_CONFIGURED,
    STATUS_SOURCE_UNAVAILABLE,
    STATUS_VERIFICATION_IN_PROGRESS,
    STATUS_VERIFIED,
)
from backend.app.services.model_inference_service import predict_with_active_model
from backend.app.services.ocr_service import (
    extract_date_of_birth,
    extract_expiry_date,
    extract_fields_from_text,
    extract_issue_date,
)
from backend.app.services.risk_engine import assess_risk


def _ensure_test_roles() -> None:
    init_db()
    db = SessionLocal()
    try:
        for u, e, n, r, pw in [
            ("odm_reviewer", "odm_rev@test.local", "ODM Reviewer", Role.REVIEWER.value, "OdmRev!Pass99"),
            ("odm_auditor", "odm_aud@test.local", "ODM Auditor", Role.AUDITOR.value, "OdmAud!Pass99"),
            ("odm_analyst", "odm_ana@test.local", "ODM Analyst", Role.ANALYST.value, "OdmAna!Pass99"),
        ]:
            if not db.query(User).filter(User.username == u).first():
                db.add(User(username=u, email=e, name=n, role=r, password_hash=hash_password(pw), is_active=True))
        db.commit()
    finally:
        db.close()


def _login(client: TestClient, username: str, password: str) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ---------------------------------------------------------------------------
# 1. OCR field extraction, issue/expiry dates, confidence honesty & RBAC edit
# ---------------------------------------------------------------------------

def test_ocr_extracts_issue_expiry_and_month_name_dates():
    sample = (
        "REPUBLIC OF INDIA\n"
        "PASSPORT\n"
        "Name: Priya Nair\n"
        "DOB: 14 Aug 1992\n"
        "Passport No: K9876543\n"
        "Date of Issue: 05 Jan 2021\n"
        "Date of Expiry: 04 Jan 2031\n"
        "Address: 12 MG Road, Bengaluru 560001\n"
    )
    assert extract_date_of_birth(sample) == "14 Aug 1992"
    assert extract_issue_date(sample) == "05 Jan 2021"
    assert extract_expiry_date(sample) == "04 Jan 2031"

    fields, confs, _ = extract_fields_from_text(sample, lines_with_conf=[], avg_confidence=None)
    assert fields["name"] == "Priya Nair"
    assert fields["issue_date"] == "05 Jan 2021"
    assert fields["expiry_date"] == "04 Jan 2031"
    assert fields["passport_number"] == "K9876543"
    # Never fabricate confidence when OCR engine didn't supply one
    assert confs["issue_date"]["confidence"] is None
    assert confs["issue_date"]["level"] == "UNAVAILABLE"


def test_reviewer_field_correction_audit_and_auditor_source_line_masking():
    _ensure_test_roles()
    rate_limiter.reset()
    req_id = "odm-case-test-001"

    db = SessionLocal()
    try:
        existing = db.query(Screening).filter(Screening.request_id == req_id).first()
        if existing:
            db.delete(existing)
            db.commit()
        db.add(
            Screening(
                request_id=req_id,
                filename="synthetic_id.png",
                document_type="Aadhaar Card",
                risk_score=10,
                classification="INSUFFICIENT_EVIDENCE",
                evidence_coverage=0.25,
                case_status="PENDING_REVIEW",
                applicant_name="Rohan Verma",
                applicant_id_number_masked="XXXX XXXX 1098",
                extracted_fields={"name": "Rohan Varma", "aadhaar_number": "987654321098"},
                field_confidences={
                    "name": {"confidence": 0.62, "confidence_pct": 62.0, "level": "LOW", "source_line": "Name: Rohan Varma"},
                    "aadhaar_number": {"confidence": 0.91, "confidence_pct": 91.0, "level": "HIGH", "source_line": "9876 5432 1098"},
                },
                raw_text="Name: Rohan Varma\n9876 5432 1098",
                ocr_engine="tesseract",
                ocr_confidence=0.76,
                is_demo=True,
                data_source="demo",
            )
        )
        db.commit()
    finally:
        db.close()

    with TestClient(app) as client:
        rev_hdr = _login(client, "odm_reviewer", "OdmRev!Pass99")
        aud_hdr = _login(client, "odm_auditor", "OdmAud!Pass99")
        ana_hdr = _login(client, "odm_analyst", "OdmAna!Pass99")

        # Auditor & Analyst cannot modify extracted fields
        assert client.patch(
            f"/api/v1/cases/{req_id}/fields",
            headers=aud_hdr,
            json={"fields": {"name": "Blocked"}, "reason": "Auditor should be blocked"},
        ).status_code == 403
        assert client.patch(
            f"/api/v1/cases/{req_id}/fields",
            headers=ana_hdr,
            json={"fields": {"name": "Blocked"}, "reason": "Analyst should be blocked"},
        ).status_code == 403

        # Auditor receives masked source_line and masked PII
        aud_detail = client.get(f"/api/v1/cases/{req_id}", headers=aud_hdr)
        assert aud_detail.status_code == 200
        aud_json = aud_detail.json()
        assert aud_json["pii_masked"] is True
        assert aud_json["field_confidences"]["aadhaar_number"]["source_line"] == "[MASKED FOR PRIVACY]"
        assert "987654321098" not in aud_detail.text

        # Reviewer corrects field -> marks MANUAL, confidence=None, writes audit event
        r_fix = client.patch(
            f"/api/v1/cases/{req_id}/fields",
            headers=rev_hdr,
            json={"fields": {"name": "Rohan Verma", "issue_date": "2022-03-10"}, "reason": "Confirmed spelling from original"},
        )
        assert r_fix.status_code == 200, r_fix.text
        assert set(r_fix.json()["changed_fields"]) == {"name", "issue_date"}

        rev_detail = client.get(f"/api/v1/cases/{req_id}", headers=rev_hdr).json()
        assert rev_detail["extracted_fields"]["name"] == "Rohan Verma"
        assert rev_detail["field_confidences"]["name"]["level"] == "MANUAL"
        assert rev_detail["field_confidences"]["name"]["confidence"] is None

        db = SessionLocal()
        try:
            ev = db.query(AuditLog).filter(AuditLog.event_id == r_fix.json()["audit_event_id"]).first()
            assert ev is not None
            assert ev.action == "CASE_FIELDS_CORRECTED"
        finally:
            db.close()


# ---------------------------------------------------------------------------
# 2. DigiLocker modular integration (truthful states & mocked HTTP responses)
# ---------------------------------------------------------------------------

def test_digilocker_states_and_never_increases_risk_when_unavailable():
    adapter = DigiLockerAdapter()
    orig_id, orig_sec, orig_base, orig_redir = (
        settings.digilocker_client_id,
        settings.digilocker_client_secret,
        settings.digilocker_api_base,
        settings.digilocker_redirect_uri,
    )
    try:
        # 1. Unconfigured -> NOT_CONFIGURED
        settings.digilocker_client_id = None
        settings.digilocker_client_secret = None
        settings.digilocker_api_base = None
        res_nc = adapter.verify(document_type="Aadhaar Card", document_number="987654321098")
        assert res_nc.status == STATUS_NOT_CONFIGURED
        assert res_nc.verified is False

        # 2. Configured, missing consent token -> VERIFICATION_IN_PROGRESS
        settings.digilocker_client_id = "test-cid"
        settings.digilocker_client_secret = "test-csecret"
        settings.digilocker_api_base = "https://digilocker.example.test"
        settings.digilocker_redirect_uri = "https://shieldx.example.test/callback"

        auth_url = adapter.build_oauth_authorize_url(state="s1", code_challenge="cc1")
        assert auth_url is not None and "code_challenge_method=S256" in auth_url

        res_wip = adapter.verify(document_type="Aadhaar Card", document_number="987654321098")
        assert res_wip.status == STATUS_VERIFICATION_IN_PROGRESS
        assert res_wip.verified is False

        # 3. Mocked 200 Verified -> VERIFIED
        mock_ok = MagicMock()
        mock_ok.status_code = 200
        mock_ok.json.return_value = {"verified": True, "reference_id": "DL-REF-123", "issuer": "UIDAI"}
        with patch.object(auth_src_mod.httpx, "Client") as mock_cli:
            mock_cli.return_value.__enter__.return_value.post.return_value = mock_ok
            res_ok = adapter.verify(document_type="Aadhaar Card", consent_token="tok-123")
        assert res_ok.status == STATUS_VERIFIED
        assert res_ok.verified is True
        assert res_ok.reference == "DL-REF-123"

        # 4. Mocked 200 Mismatch -> MISMATCH
        mock_mm = MagicMock()
        mock_mm.status_code = 200
        mock_mm.json.return_value = {"verified": False, "mismatch": True, "message": "DOB mismatch"}
        with patch.object(auth_src_mod.httpx, "Client") as mock_cli:
            mock_cli.return_value.__enter__.return_value.post.return_value = mock_mm
            res_mm = adapter.verify(document_type="Aadhaar Card", consent_token="tok-123")
        assert res_mm.status == STATUS_MISMATCH
        assert res_mm.verified is False

        # 5. Mocked 503 -> SOURCE_UNAVAILABLE
        mock_503 = MagicMock()
        mock_503.status_code = 503
        with patch.object(auth_src_mod.httpx, "Client") as mock_cli:
            mock_cli.return_value.__enter__.return_value.post.return_value = mock_503
            res_503 = adapter.verify(document_type="Aadhaar Card", consent_token="tok-123")
        assert res_503.status == STATUS_SOURCE_UNAVAILABLE
        assert res_503.verified is False

        # 6. Mocked timeout / connect error -> CONNECTION_FAILED
        with patch.object(auth_src_mod.httpx, "Client") as mock_cli:
            mock_cli.return_value.__enter__.return_value.post.side_effect = httpx.ConnectError("refused")
            res_cf = adapter.verify(document_type="Aadhaar Card", consent_token="tok-123")
        assert res_cf.status == STATUS_CONNECTION_FAILED
        assert res_cf.verified is False

        # None of the unavailable/failed states may add risk score points!
        for st_res in (res_nc, res_wip, res_503, res_cf):
            ra = assess_risk(ocr_confidence=None, ocr_engine="unavailable", authorized_source=st_res.as_dict())
            assert ra["risk_score"] == 0
            assert ra["classification"] == "INSUFFICIENT_EVIDENCE"
    finally:
        settings.digilocker_client_id = orig_id
        settings.digilocker_client_secret = orig_sec
        settings.digilocker_api_base = orig_base
        settings.digilocker_redirect_uri = orig_redir


# ---------------------------------------------------------------------------
# 3. ML Second Opinion (never fabricates predictions; refuses unvalidated models)
# ---------------------------------------------------------------------------

def test_ml_inference_honest_unavailable_and_refuses_unvalidated_model(tmp_path: Path):
    import joblib
    from sklearn.dummy import DummyClassifier
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from backend.app.database import Base
    from backend.app.services import model_inference_service as mis

    engine = create_engine(f"sqlite:///{(tmp_path / 'ml_test.db').as_posix()}")
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine)
    db = TestSession()

    orig_model_dir = mis.MODEL_DIR
    mis.MODEL_DIR = tmp_path.resolve()
    try:
        # 1. No active model -> honest unavailable
        res_none = predict_with_active_model(db, ocr_confidence=0.9)
        assert res_none["status"] == "unavailable"
        assert res_none["validation_status"] == "NONE_ACTIVE"
        assert res_none["classification"] is None
        assert res_none["confidence"] is None
        assert res_none["advisory_only"] is True

        # Save a tiny synthetic DummyClassifier artifact inside tmp_path
        clf = DummyClassifier(strategy="constant", constant="LOW_RISK")
        clf.fit([[0.1] * 8, [0.9] * 8], ["LOW_RISK", "REVIEW_REQUIRED"])
        art = tmp_path / "dummy.joblib"
        joblib.dump(clf, art)

        # 2. Active model WITHOUT validation metrics -> refused (UNVALIDATED_NOT_SERVED)
        mv = ModelVersion(
            version="test-unvalidated",
            model_type="risk_classifier",
            algorithm="DummyClassifier",
            status="active",
            artifact_path=str(art),
            validation_f1=None,
            validation_accuracy=None,
        )
        db.add(mv)
        db.commit()
        res_unval = predict_with_active_model(db, ocr_confidence=0.9)
        assert res_unval["status"] == "unavailable"
        assert res_unval["validation_status"] == "UNVALIDATED_NOT_SERVED"
        assert res_unval["classification"] is None

        # 3. Active model WITH validation metrics -> served as advisory VALIDATED second opinion
        mv.validation_f1 = 0.84
        mv.validation_accuracy = 0.86
        mv.validation_samples = 40
        db.commit()
        res_ok = predict_with_active_model(db, ocr_confidence=0.9)
        assert res_ok["status"] == "predicted"
        assert res_ok["validation_status"] == "VALIDATED"
        assert res_ok["advisory_only"] is True
        assert res_ok["classification"] == "LOW_RISK"
        assert res_ok["validation_metrics"]["validation_f1"] == 0.84
    finally:
        mis.MODEL_DIR = orig_model_dir
        db.close()
        engine.dispose()
