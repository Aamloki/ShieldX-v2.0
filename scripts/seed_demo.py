"""Explicitly seed clearly-tagged DEMO records (refuses to run in production!)."""
from __future__ import annotations

import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.audit_service import create_audit_event  # noqa: E402
from backend.app.core.config import settings  # noqa: E402
from backend.app.database import SessionLocal, init_db  # noqa: E402
from backend.app.models import CaseDecision, LearningSample, Screening, User  # noqa: E402
from backend.app.services import risk_engine  # noqa: E402

DEMO_CASES = [
    ("DEMO: Aarav Mehta", "Aadhaar Card", "XXXX XXXX 4821", 0.91, 0.14, 0.78, "VERIFIED"),
    ("DEMO: Ananya Roy", "PAN Card", "XXXXX1234X", 0.88, 0.18, None, "PENDING_REVIEW"),
    ("DEMO: Rohan Kulkarni", "Passport", "XXXX4912", 0.72, 0.56, 0.42, "ESCALATED"),
    ("DEMO: Kavya Nair", "Voter ID", "XXXX9910", 0.41, 0.25, None, "PENDING_REVIEW"),
    ("DEMO: Vikram Singh", "Driver’s License", "XXXX7741", 0.84, 0.74, 0.34, "REJECTED"),
    ("DEMO: Meera Iyer", "Aadhaar Card", "XXXX XXXX 6190", None, None, None, "UNABLE_TO_DETERMINE"),
]


def main() -> int:
    if settings.is_production:
        print("REFUSED: seed_demo.py cannot run when SHIELDX_ENV=production.")
        return 1

    init_db()
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.role == "Administrator").first()
        reviewer = db.query(User).filter(User.role == "Reviewer").first()
        for idx, (name, doc_type, masked_id, ocr_c, anom, face_s, status) in enumerate(DEMO_CASES):
            rid = f"demo-{uuid.uuid4().hex[:12]}"
            ra = risk_engine.assess_risk(
                ocr_confidence=ocr_c,
                ocr_engine="demo_seed" if ocr_c is not None else "unavailable",
                anomaly_score=anom,
                face_result={"performed": face_s is not None, "similarity": face_s, "provider": "demo_seed", "biometric_grade": False} if face_s is not None else None,
            )
            created = datetime.now(timezone.utc) - timedelta(days=idx * 2)
            s = Screening(
                request_id=rid,
                filename=f"demo_{doc_type.lower().replace(' ', '_')}_{idx}.png",
                document_type=doc_type,
                risk_score=ra["risk_score"],
                classification=ra["classification"],
                evidence_coverage=ra["evidence_coverage"],
                case_status=status,
                priority="URGENT" if ra["classification"] == "HIGH_RISK" else "NORMAL",
                created_by_user_id=admin.id if admin else None,
                reviewed_by_user_id=reviewer.id if (reviewer and status != "PENDING_REVIEW") else None,
                reviewed_at=created + timedelta(hours=3) if status != "PENDING_REVIEW" else None,
                applicant_name=name,
                applicant_id_number_masked=masked_id,
                applicant_country="India",
                ocr_confidence=ocr_c,
                ocr_engine="demo_seed" if ocr_c is not None else "unavailable",
                quality_grade="GOOD" if (ocr_c or 0) >= 0.8 else ("POOR" if ocr_c else "UNKNOWN"),
                quality_score=0.86 if (ocr_c or 0) >= 0.8 else (0.48 if ocr_c else None),
                face_similarity=face_s,
                anomaly_score=anom,
                risk_assessment_data=ra,
                ai_assessment_snapshot={"classification": ra["classification"], "risk_score": ra["risk_score"]},
                authorized_source_data={"provider": "DigiLocker", "status": "NOT_CONFIGURED", "verified": False, "message": "Demo record — no external lookup performed."},
                data_source="demo",
                is_demo=True,
                created_at=created,
            )
            db.add(s)
            db.flush()
            db.add(LearningSample(screening_id=s.id, risk_score=s.risk_score, classification=s.classification, ocr_confidence=ocr_c, anomaly_score=anom, face_similarity=face_s, evidence_coverage=ra["evidence_coverage"]))
            ev = create_audit_event(db, action="DEMO_CASE_SEEDED", result=s.classification, request_id=rid, actor_username="seed_demo", actor_role="SYSTEM", entity_type="case", entity_id=rid, details="Clearly tagged synthetic demonstration case.")
            db.add(CaseDecision(screening_id=s.id, decision_type="AI_INITIAL", previous_status=None, new_status="PENDING_REVIEW", ai_classification_at_time=s.classification, ai_risk_score_at_time=s.risk_score, justification="Synthetic demo baseline record.", actor_name="ShieldX Demo Seeder", actor_role="SYSTEM", audit_event_id=ev.event_id))
            if status != "PENDING_REVIEW":
                db.add(CaseDecision(screening_id=s.id, decision_type="HUMAN_REVIEW", previous_status="PENDING_REVIEW", new_status=status, ai_classification_at_time=s.classification, ai_risk_score_at_time=s.risk_score, justification="Synthetic demo disposition for evaluation.", actor_name=reviewer.name if reviewer else "Demo Reviewer", actor_role="Reviewer", audit_event_id=ev.event_id))
        db.commit()
        print(f"Seeded {len(DEMO_CASES)} clearly-tagged DEMO records.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
