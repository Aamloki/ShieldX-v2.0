from __future__ import annotations

import shutil
import tempfile
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..audit_service import create_audit_event
from ..core.config import settings
from ..core.privacy import mask_document_number, sanitize_filename
from ..core.rate_limit import RateLimitBackendUnavailable, rate_limiter
from ..core.storage import secure_storage
from ..database import get_db
from ..models import (
    CaseDecision,
    CaseDocument,
    IntegrationLog,
    LearningSample,
    RiskFlag,
    Screening,
)
from ..rbac import AuthenticatedUser, require_permission
from ..schemas.schemas import VerificationResponse
from ..services import (
    anomaly_service,
    cross_document as cross_doc_service,
    face_service,
    hash_service,
    ocr_service,
    preprocess,
    risk_engine,
)
from ..services.authorized_source_service import authorized_source_service
from ..services.model_inference_service import ModelInferenceError, predict_with_active_model
from ..utils.file_utils import allowed_file, read_upload_bytes, verify_magic_bytes
from .serializers import create_notification, get_system_settings

router = APIRouter(tags=["Screening Pipeline"])


def _find_duplicates(db: Session, sha256_hex: str, phash: str | None) -> list[dict]:
    matches: list[dict] = []
    seen_ids: set[str] = set()

    exact_rows = (
        db.query(Screening)
        .filter(Screening.document_hash == sha256_hex)
        .order_by(Screening.created_at.desc())
        .limit(5)
        .all()
    )
    for row in exact_rows:
        seen_ids.add(row.request_id)
        matches.append({
            "request_id": row.request_id,
            "match_type": "EXACT_SHA256",
            "hamming_distance": 0,
            "document_type": row.document_type,
            "case_status": row.case_status,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        })

    if phash:
        recent_rows = (
            db.query(Screening.request_id, Screening.perceptual_hash, Screening.document_type, Screening.case_status, Screening.created_at)
            .filter(Screening.perceptual_hash.isnot(None))
            .order_by(Screening.created_at.desc())
            .limit(200)
            .all()
        )
        for req_id, other_phash, d_type, c_status, c_at in recent_rows:
            if req_id in seen_ids:
                continue
            dist = hash_service.hamming_distance_hex(phash, other_phash)
            if dist is not None and dist <= 6:
                matches.append({
                    "request_id": req_id,
                    "match_type": "NEAR_VISUAL_DHASH",
                    "hamming_distance": dist,
                    "document_type": d_type,
                    "case_status": c_status,
                    "created_at": c_at.isoformat() if c_at else None,
                })
                if len(matches) >= 8:
                    break
    return matches


@router.post("/api/v1/verify/document", response_model=VerificationResponse)
async def verify_document(
    document: UploadFile = File(...),
    selfie: UploadFile | None = File(None),
    supporting_doc: UploadFile | None = File(None),
    back_doc: UploadFile | None = File(None),
    applicant_name: str | None = Form(None),
    applicant_dob: str | None = Form(None),
    applicant_id_number: str | None = Form(None),
    applicant_address: str | None = Form(None),
    applicant_country: str | None = Form(None),
    document_type: str | None = Form(None),
    ocr_language: str | None = Form("eng"),
    consent_recorded: bool = Form(True),
    digilocker_consent_token: str | None = Form(None),
    passport_number: str | None = Form(None),
    nationality: str | None = Form(None),
    gender: str | None = Form(None),
    passport_expiry: str | None = Form(None),
    visa_number: str | None = Form(None),
    visa_type: str | None = Form(None),
    visa_entry_validation: str | None = Form(None),
    visa_stay_duration: str | None = Form(None),
    visa_expiry: str | None = Form(None),
    aadhaar_number: str | None = Form(None),
    voter_id_number: str | None = Form(None),
    voter_state: str | None = Form(None),
    pan_number: str | None = Form(None),
    pan_father_name: str | None = Form(None),
    dl_number: str | None = Form(None),
    dl_state: str | None = Form(None),
    dl_issue_date: str | None = Form(None),
    dl_valid_till: str | None = Form(None),
    dl_vehicle_class: str | None = Form(None),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission("screen")),
):
    started_at = time.monotonic()

    # Rate limit uploads (fail closed if shared backend is unavailable in production)
    try:
        ok, retry = rate_limiter.check(
            f"upload:user:{user.id}", settings.upload_rate_limit, settings.upload_rate_window_s
        )
    except RateLimitBackendUnavailable:
        raise HTTPException(
            status_code=503,
            detail="Rate-limiting service is temporarily unavailable. Please retry shortly.",
            headers={"Retry-After": "30"},
        )
    if not ok:
        raise HTTPException(
            status_code=429,
            detail=f"Upload rate limit exceeded. Retry in {retry} seconds.",
            headers={"Retry-After": str(retry)},
        )

    sys_cfg = get_system_settings(db)
    if sys_cfg.get("consent_required") and not consent_recorded:
        raise HTTPException(
            status_code=400,
            detail="Applicant consent must be recorded before screening submission.",
        )

    if applicant_dob:
        try:
            dob = date.fromisoformat(applicant_dob.strip())
            if dob > date.today():
                raise HTTPException(status_code=400, detail="Date of birth cannot be in the future.")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date of birth format (expected YYYY-MM-DD).")

    # File extension checks
    if not document.filename or not allowed_file(document.filename):
        raise HTTPException(status_code=400, detail="Unsupported document file type (JPG, PNG, WebP, or PDF).")
    if selfie and (not selfie.filename or not allowed_file(selfie.filename, selfie=True)):
        raise HTTPException(status_code=400, detail="Unsupported selfie file type (JPG, PNG, or WebP).")
    if supporting_doc and (not supporting_doc.filename or not allowed_file(supporting_doc.filename)):
        raise HTTPException(status_code=400, detail="Unsupported supporting document file type.")
    if back_doc and (not back_doc.filename or not allowed_file(back_doc.filename)):
        raise HTTPException(status_code=400, detail="Unsupported back-side document file type.")

    # Read & magic-byte verify uploads
    try:
        doc_bytes = await read_upload_bytes(document)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    ok_doc, doc_mime, err_doc = verify_magic_bytes(doc_bytes, document.filename)
    if not ok_doc:
        raise HTTPException(status_code=400, detail=err_doc)

    selfie_bytes = None
    selfie_mime = None
    if selfie:
        try:
            selfie_bytes = await read_upload_bytes(selfie)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        ok_s, selfie_mime, err_s = verify_magic_bytes(selfie_bytes, selfie.filename, selfie=True)
        if not ok_s:
            raise HTTPException(status_code=400, detail=err_s)

    supp_bytes = None
    supp_mime = None
    if supporting_doc:
        try:
            supp_bytes = await read_upload_bytes(supporting_doc)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        ok_sp, supp_mime, err_sp = verify_magic_bytes(supp_bytes, supporting_doc.filename)
        if not ok_sp:
            raise HTTPException(status_code=400, detail=err_sp)

    back_bytes = None
    back_mime = None
    if back_doc:
        try:
            back_bytes = await read_upload_bytes(back_doc)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        ok_bk, back_mime, err_bk = verify_magic_bytes(back_bytes, back_doc.filename)
        if not ok_bk:
            raise HTTPException(status_code=400, detail=err_bk)

    request_id = str(uuid.uuid4())
    effective_lang = (ocr_language or settings.default_ocr_lang or "eng").strip()[:32]
    doc_suffix = Path(document.filename).suffix.lower() or ".bin"
    temp_dir = Path(tempfile.mkdtemp(prefix=f"shieldx_{request_id[:8]}_"))

    try:
        # Write temporary working copies for OpenCV/OCR
        doc_tmp = str(temp_dir / f"primary{doc_suffix}")
        Path(doc_tmp).write_bytes(doc_bytes)

        selfie_tmp = None
        if selfie_bytes is not None and selfie and selfie.filename:
            selfie_tmp = str(temp_dir / f"selfie{Path(selfie.filename).suffix.lower() or '.jpg'}")
            Path(selfie_tmp).write_bytes(selfie_bytes)

        supp_tmp = None
        if supp_bytes is not None and supporting_doc and supporting_doc.filename:
            supp_tmp = str(temp_dir / f"supporting{Path(supporting_doc.filename).suffix.lower() or '.bin'}")
            Path(supp_tmp).write_bytes(supp_bytes)

        # 1. PDF conversion + page count
        page_count = 1
        process_path = doc_tmp
        if doc_suffix == ".pdf":
            page_count = preprocess.get_pdf_page_count(doc_tmp)
            try:
                process_path = preprocess.pdf_to_image(doc_tmp)
            except preprocess.PdfProcessingError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

        # 2. Preprocess primary document & compute quality
        prepped = preprocess.preprocess_document(process_path)
        preview_bytes = preprocess.image_to_png_bytes(prepped["original_image"])
        doc_quality = prepped["quality"]

        # 3. SHA-256 + perceptual duplicate hash
        document_hash = hash_service.calculate_sha256_bytes(doc_bytes)
        phash = hash_service.calculate_dhash_from_image(prepped["original_image"][:, :, ::-1])
        duplicate_matches = _find_duplicates(db, document_hash, phash)

        # 4. Multilingual OCR + field-level confidence + checksum/MRZ rules
        ocr_result = ocr_service.hybrid_ocr(
            prepped["image"],
            source_path=doc_tmp if doc_suffix == ".pdf" else process_path,
            language=effective_lang,
            document_type_hint=document_type,
        )

        # 5. Applicant + Cross-document comparison
        effective_doc_type = document_type or ocr_result.get("fields", {}).get("detected_document_type") or "Identity Document"
        applicant_fields = {
            "name": applicant_name,
            "date_of_birth": applicant_dob,
            "document_number": applicant_id_number or aadhaar_number or pan_number or passport_number or voter_id_number or dl_number,
            "address": applicant_address,
            "gender": gender,
        }

        supporting_fields = None
        supporting_field_conf = None
        if supp_tmp:
            s_process = supp_tmp
            if Path(supp_tmp).suffix.lower() == ".pdf":
                try:
                    s_process = preprocess.pdf_to_image(supp_tmp)
                except preprocess.PdfProcessingError:
                    s_process = supp_tmp
            if not s_process.lower().endswith(".pdf"):
                prepped_supp = preprocess.preprocess_document(s_process)
                supp_ocr = ocr_service.hybrid_ocr(
                    prepped_supp["image"],
                    source_path=supp_tmp if supp_tmp.lower().endswith(".pdf") else s_process,
                    language=effective_lang,
                )
                supporting_fields = supp_ocr.get("fields", {})
                supporting_field_conf = supp_ocr.get("field_confidences", {})

        cross_document = cross_doc_service.compare_documents(
            primary_fields=ocr_result.get("fields", {}),
            supporting_fields=supporting_fields,
            applicant_fields=applicant_fields,
            primary_field_confidences=ocr_result.get("field_confidences", {}),
            supporting_field_confidences=supporting_field_conf,
        )

        # 6. Forensic anomaly indicators
        anomalies = anomaly_service.analyze_document(prepped["image"], source_path=doc_tmp)

        # 7. Identity / Face & passive liveness
        face_result = {
            "performed": False,
            "status": "NOT_SUBMITTED",
            "similarity": None,
            "confidence_band": "UNAVAILABLE",
            "provider": None,
            "biometric_grade": False,
            "liveness": {"performed": False, "status": "NOT_SUBMITTED", "certified_pad": False, "signals": []},
            "thresholds": {"match": settings.face_match_threshold, "review": settings.face_review_threshold},
            "notes": "No selfie was submitted with this case.",
            "disclaimer": "Absent selfie is not treated as evidence of fraud.",
        }
        if selfie_tmp:
            face_result = face_service.compare_faces(prepped["original_image"], selfie_tmp)

        # 8. Authorized Source Verification (strictly truthful!)
        try:
            authorized_source = authorized_source_service.verify_document(
                document_type=effective_doc_type,
                document_number=applicant_fields.get("document_number"),
                name=applicant_name,
                dob=applicant_dob,
                consent_token=digilocker_consent_token,
            )
        except Exception as exc:
            authorized_source = {
                "provider": "DigiLocker",
                "status": "UNAVAILABLE",
                "verified": False,
                "reference": None,
                "message": f"Authorized-source check encountered an error: {type(exc).__name__}.",
                "data": {},
            }

        db.add(
            IntegrationLog(
                provider=authorized_source.get("provider", "DigiLocker"),
                request_id=request_id,
                status=authorized_source.get("status", "UNKNOWN"),
                reference_id=authorized_source.get("reference"),
                response_code=authorized_source.get("response_code"),
                latency_ms=authorized_source.get("latency_ms"),
                message=authorized_source.get("message"),
            )
        )

        # 9. Active ML Model Inference (advisory second opinion)
        cd_summary = cross_document.get("summary") or {}
        prelim_coverage = 0.0
        try:
            learned_prediction = predict_with_active_model(
                db=db,
                ocr_confidence=ocr_result.get("avg_confidence"),
                face_similarity=face_result.get("similarity"),
                anomaly_score=anomalies.get("anomaly_score"),
                quality_score=doc_quality.get("score"),
                cross_doc_score=(cross_document["score"] / 100.0) if cross_document.get("score") is not None else None,
                contradiction_count=int(cd_summary.get("contradictions", 0)),
                duplicate_flagged=bool(duplicate_matches),
                evidence_coverage=prelim_coverage,
            )
        except ModelInferenceError as exc:
            learned_prediction = {"status": "unavailable", "reason": str(exc), "classification": None, "confidence": None}

        # 10. Evidence-Based Explainable Risk Assessment
        risk = risk_engine.assess_risk(
            ocr_confidence=ocr_result.get("avg_confidence"),
            ocr_engine=ocr_result.get("engine"),
            field_validations=ocr_result.get("validations"),
            document_quality=doc_quality,
            anomaly_score=anomalies.get("anomaly_score"),
            anomaly_indicators=anomalies.get("indicators", []),
            cross_document=cross_document,
            face_result=face_result,
            authorized_source=authorized_source,
            duplicate_matches=duplicate_matches,
            learned_prediction=learned_prediction,
            extracted_fields=ocr_result.get("fields", {}),
        )

        # Determine initial priority & case status (never auto-reject or auto-approve!)
        cls = risk["classification"]
        priority = "URGENT" if cls == "HIGH_RISK" else "HIGH" if (duplicate_matches or cd_summary.get("contradictions", 0) > 0) else "NORMAL"
        initial_case_status = "PENDING_REVIEW"

        # 11. Persist documents securely (encrypted at rest when STORAGE_ENCRYPTION_KEY is configured!)
        stored_docs_meta: list[dict] = []
        primary_rel, primary_enc, primary_sha = secure_storage.save_bytes(
            doc_bytes, request_id=request_id, suffix=doc_suffix, subdir="documents"
        )
        preview_rel, _, _ = secure_storage.save_bytes(
            preview_bytes, request_id=request_id, suffix=".png", subdir="previews"
        )

        retention_days = int(sys_cfg.get("retention_days") or settings.default_retention_days)
        retention_exp = datetime.now(timezone.utc) + timedelta(days=retention_days)
        processing_ms = int((time.monotonic() - started_at) * 1000)

        masked_id = mask_document_number(applicant_fields.get("document_number"), effective_doc_type)

        # Store only masked sensitive identifiers inside verification_data JSON
        verification_data = {
            "document_type": effective_doc_type,
            "nationality": nationality,
            "gender": gender,
            "passport_number_masked": mask_document_number(passport_number, "Passport"),
            "passport_expiry": passport_expiry,
            "visa_number_masked": mask_document_number(visa_number, "Visa"),
            "visa_type": visa_type,
            "visa_entry_validation": visa_entry_validation,
            "visa_stay_duration": visa_stay_duration,
            "visa_expiry": visa_expiry,
            "aadhaar_number_masked": mask_document_number(aadhaar_number, "Aadhaar Card"),
            "voter_id_number_masked": mask_document_number(voter_id_number, "Voter ID"),
            "voter_state": voter_state,
            "pan_number_masked": mask_document_number(pan_number, "PAN Card"),
            "pan_father_name": pan_father_name,
            "dl_number_masked": mask_document_number(dl_number, "Driver's License"),
            "dl_state": dl_state,
            "dl_issue_date": dl_issue_date,
            "dl_valid_till": dl_valid_till,
            "dl_vehicle_class": dl_vehicle_class,
        }

        ai_snapshot = {
            "risk_score": risk["risk_score"],
            "classification": risk["classification"],
            "evidence_coverage_pct": risk["evidence_coverage_pct"],
            "flagged_factor_count": risk["flagged_factor_count"],
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "ocr_engine": ocr_result.get("engine"),
            "face_provider": face_result.get("provider"),
            "ml_model_version": learned_prediction.get("version") if learned_prediction else None,
        }

        screening = Screening(
            request_id=request_id,
            filename=sanitize_filename(document.filename),
            document_type=effective_doc_type,
            risk_score=risk["risk_score"],
            classification=cls,
            evidence_coverage=risk["evidence_coverage"],
            case_status=initial_case_status,
            priority=priority,
            created_by_user_id=user.id,
            applicant_name=(applicant_name or "").strip() or None,
            applicant_dob=applicant_dob,
            applicant_id_number_masked=masked_id,
            applicant_country=(applicant_country or nationality or "").strip() or None,
            applicant_address=(applicant_address or "").strip() or None,
            consent_recorded=bool(consent_recorded),
            document_hash=document_hash,
            perceptual_hash=phash,
            is_duplicate_flagged=bool(duplicate_matches),
            ocr_confidence=ocr_result.get("avg_confidence"),
            ocr_engine=ocr_result.get("engine"),
            ocr_language=ocr_result.get("language"),
            quality_grade=doc_quality.get("grade"),
            quality_score=doc_quality.get("score"),
            face_similarity=face_result.get("similarity"),
            face_status=face_result.get("status"),
            anomaly_score=anomalies.get("anomaly_score"),
            processing_ms=processing_ms,
            verification_data=verification_data,
            extracted_fields=ocr_result.get("fields", {}),
            field_confidences=ocr_result.get("field_confidences", {}),
            raw_text=ocr_result.get("text", ""),
            document_quality=doc_quality,
            anomalies_data=anomalies.get("indicators", []),
            cross_document_data=cross_document,
            face_data=face_result,
            authorized_source_data=authorized_source,
            risk_assessment_data=risk,
            learned_model_data=learned_prediction,
            ai_assessment_snapshot=ai_snapshot,
            duplicate_matches=duplicate_matches,
            data_source="demo" if settings.is_demo else "production",
            is_demo=settings.is_demo,
            retention_expires_at=retention_exp,
        )
        db.add(screening)
        db.flush()

        # Persist CaseDocument rows
        cd_primary = CaseDocument(
            screening_id=screening.id,
            doc_role="primary",
            original_filename=sanitize_filename(document.filename),
            mime_type=doc_mime,
            file_size_bytes=len(doc_bytes),
            sha256_hash=primary_sha,
            perceptual_hash=phash,
            storage_path=primary_rel,
            preview_storage_path=preview_rel,
            is_encrypted=primary_enc,
            page_count=page_count,
            uploaded_by_user_id=user.id,
        )
        db.add(cd_primary)
        stored_docs_meta.append({"doc_role": "primary", "filename": cd_primary.original_filename, "sha256_hash": primary_sha, "is_encrypted": primary_enc})

        if back_bytes is not None and back_doc and back_doc.filename and back_mime:
            bk_rel, bk_enc, bk_sha = secure_storage.save_bytes(
                back_bytes, request_id=request_id, suffix=Path(back_doc.filename).suffix.lower() or ".bin"
            )
            db.add(CaseDocument(
                screening_id=screening.id, doc_role="back",
                original_filename=sanitize_filename(back_doc.filename), mime_type=back_mime,
                file_size_bytes=len(back_bytes), sha256_hash=bk_sha,
                storage_path=bk_rel, is_encrypted=bk_enc, uploaded_by_user_id=user.id,
            ))
            stored_docs_meta.append({"doc_role": "back", "filename": sanitize_filename(back_doc.filename), "sha256_hash": bk_sha, "is_encrypted": bk_enc})

        if selfie_bytes is not None and selfie and selfie.filename and selfie_mime:
            sf_rel, sf_enc, sf_sha = secure_storage.save_bytes(
                selfie_bytes, request_id=request_id, suffix=Path(selfie.filename).suffix.lower() or ".jpg"
            )
            db.add(CaseDocument(
                screening_id=screening.id, doc_role="selfie",
                original_filename=sanitize_filename(selfie.filename), mime_type=selfie_mime,
                file_size_bytes=len(selfie_bytes), sha256_hash=sf_sha,
                storage_path=sf_rel, is_encrypted=sf_enc, uploaded_by_user_id=user.id,
            ))
            stored_docs_meta.append({"doc_role": "selfie", "filename": sanitize_filename(selfie.filename), "sha256_hash": sf_sha, "is_encrypted": sf_enc})

        if supp_bytes is not None and supporting_doc and supporting_doc.filename and supp_mime:
            sp_rel, sp_enc, sp_sha = secure_storage.save_bytes(
                supp_bytes, request_id=request_id, suffix=Path(supporting_doc.filename).suffix.lower() or ".bin"
            )
            db.add(CaseDocument(
                screening_id=screening.id, doc_role="supporting",
                original_filename=sanitize_filename(supporting_doc.filename), mime_type=supp_mime,
                file_size_bytes=len(supp_bytes), sha256_hash=sp_sha,
                storage_path=sp_rel, is_encrypted=sp_enc, uploaded_by_user_id=user.id,
            ))
            stored_docs_meta.append({"doc_role": "supporting", "filename": sanitize_filename(supporting_doc.filename), "sha256_hash": sp_sha, "is_encrypted": sp_enc})

        # Persist initial LearningSample (raw independent features)
        db.add(
            LearningSample(
                screening_id=screening.id,
                risk_score=risk["risk_score"],
                classification=cls,
                ocr_confidence=ocr_result.get("avg_confidence"),
                face_similarity=face_result.get("similarity"),
                anomaly_score=anomalies.get("anomaly_score"),
                quality_score=doc_quality.get("score"),
                cross_doc_score=(cross_document["score"] / 100.0) if cross_document.get("score") is not None else None,
                contradiction_count=int(cd_summary.get("contradictions", 0)),
                duplicate_flagged=1 if duplicate_matches else 0,
                evidence_coverage=risk["evidence_coverage"],
            )
        )

        # Persist RiskFlags
        for item in anomalies.get("indicators", []):
            db.add(RiskFlag(
                screening_id=screening.id,
                flag_type=item.get("type", "anomaly"),
                factor_key="document_integrity",
                severity=item.get("severity", "medium"),
                confidence=item.get("confidence"),
                evidence_ref=item.get("evidence_ref"),
                description=item.get("explanation", "Anomaly indicator detected."),
            ))
        for f in risk["factors"]:
            if f["status"] in {"FLAGGED", "CAUTION"}:
                db.add(RiskFlag(
                    screening_id=screening.id,
                    flag_type=f["status"].lower(),
                    factor_key=f["factor_key"],
                    severity=f["severity"].lower(),
                    confidence=f.get("confidence"),
                    evidence_ref=(f.get("evidence_refs") or [None])[0],
                    description=f["explanation"],
                ))

        # Audit event with real authenticated actor attribution!
        audit_ev = create_audit_event(
            db,
            action="DOCUMENT_SCREENING_COMPLETED",
            result=cls,
            request_id=request_id,
            actor_id=str(user.id),
            actor_username=user.username,
            actor_role=user.role.value,
            ip_address=user.ip_address,
            entity_type="case",
            entity_id=request_id,
            document_hash=document_hash,
            after_state={
                "classification": cls,
                "risk_score": risk["risk_score"],
                "evidence_coverage_pct": risk["evidence_coverage_pct"],
                "duplicate_flagged": bool(duplicate_matches),
                "case_status": initial_case_status,
            },
            details=f"document_type={effective_doc_type};processing_ms={processing_ms};ocr_engine={ocr_result.get('engine')}",
        )

        # Record immutable baseline AI decision entry
        db.add(
            CaseDecision(
                screening_id=screening.id,
                decision_type="AI_INITIAL",
                previous_status=None,
                new_status=initial_case_status,
                ai_classification_at_time=cls,
                ai_risk_score_at_time=risk["risk_score"],
                is_override=False,
                justification=(
                    f"Initial evidence-based assessment: {cls} (score {risk['risk_score']}/100, "
                    f"coverage {risk['evidence_coverage_pct']}%). Pending authorized human review."
                ),
                evidence_refs=[f"sha256:{document_hash[:16]}"],
                actor_name="ShieldX Assessment Engine",
                actor_role="SYSTEM",
                audit_event_id=audit_ev.event_id,
            )
        )

        # Notify reviewers for actionable cases
        if cls == "HIGH_RISK" or duplicate_matches:
            create_notification(
                db,
                recipient_role="Reviewer",
                title=f"Priority case pending review ({cls.replace('_', ' ')})",
                message=f"Case {request_id[:8]} ({effective_doc_type}) flagged for prompt officer review.",
                severity="high" if cls == "HIGH_RISK" else "warn",
                case_request_id=request_id,
            )
        else:
            create_notification(
                db,
                recipient_role="Reviewer",
                title="New case ready for review",
                message=f"Case {request_id[:8]} ({effective_doc_type}) submitted by {user.name}.",
                severity="info",
                case_request_id=request_id,
            )

        db.commit()

        return {
            "request_id": request_id,
            "status": "completed",
            "case_status": initial_case_status,
            "risk_score": risk["risk_score"],
            "classification": cls,
            "evidence_coverage_pct": risk["evidence_coverage_pct"],
            "is_duplicate_flagged": bool(duplicate_matches),
            "duplicate_matches": duplicate_matches,
            "learned_model": learned_prediction,
            "authorized_source": authorized_source,
            "document": {
                "ocr_confidence": ocr_result.get("avg_confidence"),
                "ocr_engine": ocr_result.get("engine"),
                "ocr_language": ocr_result.get("language"),
                "scripts_detected": ocr_result.get("scripts_detected", []),
                "extracted_fields": ocr_result.get("fields", {}),
                "field_confidences": ocr_result.get("field_confidences", {}),
                "validations": ocr_result.get("validations", {}),
                "raw_text": ocr_result.get("text", ""),
                "quality": doc_quality,
            },
            "face_verification": face_result,
            "cross_document": cross_document,
            "anomalies": anomalies.get("indicators", []),
            "risk_assessment": risk,
            "explanations": risk["explanations"],
            "documents": stored_docs_meta,
            "processing_ms": processing_ms,
            "is_demo": settings.is_demo,
        }

    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Document screening failed: {exc}") from exc
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
