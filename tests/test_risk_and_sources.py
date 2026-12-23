from __future__ import annotations

from backend.app.services import authorized_source_service, face_service, risk_engine


def test_insufficient_evidence_never_scored_as_fraud():
    res = risk_engine.assess_risk(
        ocr_confidence=None,
        ocr_engine="unavailable",
        anomaly_score=None,
        cross_document={"performed": False, "summary": {}},
        face_result={"performed": False, "status": "NOT_SUBMITTED"},
        authorized_source={"provider": "DigiLocker", "status": "NOT_CONFIGURED", "verified": False},
    )
    assert res["classification"] == "INSUFFICIENT_EVIDENCE"
    assert res["risk_score"] == 0
    assert res["evidence_coverage_pct"] < 38.0
    assert res["flagged_factor_count"] == 0


def test_contradictions_and_duplicate_produce_explainable_flags():
    res = risk_engine.assess_risk(
        ocr_confidence=0.92,
        ocr_engine="tesseract",
        anomaly_score=0.72,
        anomaly_indicators=[{"type": "editing_software_metadata", "explanation": "Photoshop tag found."}],
        cross_document={
            "performed": True,
            "mismatches": ["Name contradiction"],
            "summary": {"contradictions": 2, "matches": 0, "extraction_uncertainties": 0},
        },
        duplicate_matches=[{"request_id": "prev-1", "match_type": "EXACT_SHA256"}],
        authorized_source={"provider": "DigiLocker", "status": "NOT_CONFIGURED", "verified": False},
    )
    assert res["classification"] == "HIGH_RISK"
    assert res["risk_score"] >= 50
    # Unconfigured DigiLocker must still NOT contribute fraud points
    src_factor = next(f for f in res["factors"] if f["factor_key"] == "authorized_source")
    assert src_factor["contribution"] == 0.0
    assert src_factor["is_missing_or_unavailable"] is True
    assert len(res["recommended_next_steps"]) >= 1


def test_authorized_source_truthful_when_unconfigured():
    out = authorized_source_service.authorized_source_service.verify_document(
        document_type="Aadhaar Card",
        document_number="987654321098",
        name="Aarav Sharma",
    )
    assert out["verified"] is False
    assert out["status"] == "NOT_CONFIGURED"
    assert "DigiLocker" in out["provider"]


def test_face_provider_capabilities_honest():
    caps = face_service.get_face_provider_capabilities()
    assert caps["certified_pad_liveness"] is False
    assert "honest_status" in caps
