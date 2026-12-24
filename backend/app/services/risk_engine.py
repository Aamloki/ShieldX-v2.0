from __future__ import annotations

from datetime import date, datetime
from typing import Any


def _parse_date_any(value: str | None) -> date | None:
    if not value:
        return None
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _severity_from_points(points: float) -> str:
    if points >= 20:
        return "CRITICAL"
    if points >= 12:
        return "HIGH"
    if points >= 6:
        return "MEDIUM"
    if points > 0:
        return "LOW"
    return "NONE"


def assess_risk(
    *,
    ocr_confidence: float | None = None,
    ocr_engine: str | None = None,
    field_validations: dict[str, Any] | None = None,
    document_quality: dict[str, Any] | None = None,
    anomaly_score: float | None = None,
    anomaly_indicators: list[dict[str, Any]] | None = None,
    cross_document: dict[str, Any] | None = None,
    face_result: dict[str, Any] | None = None,
    authorized_source: dict[str, Any] | None = None,
    duplicate_matches: list[dict[str, Any]] | None = None,
    learned_prediction: dict[str, Any] | None = None,
    extracted_fields: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Evidence-based explainable risk assessment engine.

    CORE PRINCIPLES:
    1. Every signal exposes status, severity, confidence, evidence reference, and next step.
    2. Missing information, unavailable services, unconfigured DigiLocker, absent selfie,
       and failed extraction attempts are NEVER automatically scored as fraud.
    3. When decisive evidence coverage is too low, return explicit INSUFFICIENT_EVIDENCE.
    """
    factors: list[dict[str, Any]] = []
    reasons: list[str] = []
    next_steps: list[str] = []

    available_weight = 0.0
    total_possible_weight = 100.0
    raw_risk = 0.0

    # ------------------------------------------------------------------
    # 1. Document Integrity & Forensic Anomalies (max 25 pts)
    # ------------------------------------------------------------------
    ind = anomaly_indicators or []
    if anomaly_score is None:
        factors.append({
            "factor_key": "document_integrity",
            "label": "Document Integrity & Tamper Heuristics",
            "status": "UNAVAILABLE",
            "severity": "NONE",
            "confidence": None,
            "weight": 25,
            "contribution": 0.0,
            "is_missing_or_unavailable": True,
            "evidence_refs": [],
            "explanation": "Image forensic analysis was not available for this submission.",
            "recommended_action": "Inspect original document visually.",
        })
    else:
        available_weight += 25
        anom = max(0.0, min(1.0, float(anomaly_score)))
        has_editor_meta = any(i.get("type") == "editing_software_metadata" for i in ind)
        pts = min(25.0, anom * 22.0 + (8.0 if has_editor_meta else 0.0))
        # Only count as notable risk when genuine forensic markers exist
        if not ind and anom < 0.35:
            pts = anom * 8.0
            st = "CLEAR"
        elif has_editor_meta or anom >= 0.65:
            st = "FLAGGED"
        else:
            st = "CAUTION"

        raw_risk += pts
        refs = [i.get("evidence_ref", i.get("type", "anomaly")) for i in ind]
        expl = (
            "; ".join(i.get("explanation", i.get("type", "")) for i in ind[:3])
            if ind
            else f"No notable forensic anomalies triggered (heuristic score {anom:.2f})."
        )
        factors.append({
            "factor_key": "document_integrity",
            "label": "Document Integrity & Tamper Heuristics",
            "status": st,
            "severity": _severity_from_points(pts),
            "confidence": 0.65 if ind else 0.72,
            "weight": 25,
            "contribution": round(pts, 1),
            "is_missing_or_unavailable": False,
            "evidence_refs": refs or ["image_forensics:baseline"],
            "explanation": expl,
            "recommended_action": (
                "Inspect metadata, photo edges, and typography on the original document."
                if st in {"FLAGGED", "CAUTION"}
                else "No additional forensic action required."
            ),
        })
        if st in {"FLAGGED", "CAUTION"}:
            reasons.append(f"Forensic indicator(s) detected: {expl}")
            next_steps.append("Inspect original uploaded document for editing artifacts or metadata provenance.")

    # ------------------------------------------------------------------
    # 2. Duplicate Document Check (max 15 pts)
    # ------------------------------------------------------------------
    dups = duplicate_matches or []
    available_weight += 10
    if dups:
        exact_dup = any(d.get("match_type") == "EXACT_SHA256" for d in dups)
        pts = 15.0 if exact_dup else 10.0
        raw_risk += pts
        refs = [f"case:{d.get('request_id')}" for d in dups[:5]]
        expl = (
            f"Exact SHA-256 duplicate matched {len(dups)} prior case(s)."
            if exact_dup
            else f"Visually similar document matched {len(dups)} prior case(s) via perceptual hash."
        )
        factors.append({
            "factor_key": "duplicate_detection",
            "label": "Duplicate Document Check",
            "status": "FLAGGED",
            "severity": _severity_from_points(pts),
            "confidence": 0.99 if exact_dup else 0.75,
            "weight": 15,
            "contribution": round(pts, 1),
            "is_missing_or_unavailable": False,
            "evidence_refs": refs,
            "explanation": expl,
            "recommended_action": "Review linked prior case(s) to confirm legitimate resubmission vs duplicate use.",
        })
        reasons.append(expl)
        next_steps.append("Compare with matched prior case(s) before deciding.")
    else:
        factors.append({
            "factor_key": "duplicate_detection",
            "label": "Duplicate Document Check",
            "status": "CLEAR",
            "severity": "NONE",
            "confidence": 0.95,
            "weight": 15,
            "contribution": 0.0,
            "is_missing_or_unavailable": False,
            "evidence_refs": ["hash_index:sha256+dhash"],
            "explanation": "No exact or near-duplicate document found in prior case records.",
            "recommended_action": "No action required.",
        })

    # ------------------------------------------------------------------
    # 3. Document Quality & OCR Extraction Confidence (uncertainty != fraud!)
    # ------------------------------------------------------------------
    q = document_quality or {}
    q_grade = q.get("grade")
    if ocr_confidence is None or ocr_engine == "unavailable":
        # Missing/unavailable OCR is NOT fraud — lowers evidence coverage!
        factors.append({
            "factor_key": "ocr_confidence",
            "label": "OCR Extraction Confidence",
            "status": "INSUFFICIENT_DATA",
            "severity": "NONE",
            "confidence": None,
            "weight": 10,
            "contribution": 0.0,
            "is_missing_or_unavailable": True,
            "evidence_refs": [f"ocr_engine:{ocr_engine or 'unavailable'}"],
            "explanation": (
                f"Automated OCR was unavailable or returned no text (quality grade: {q_grade or 'N/A'}). "
                "This is NOT treated as evidence of fraud."
            ),
            "recommended_action": "Manually transcribe and verify document fields or request a clearer scan.",
        })
        next_steps.append("OCR unavailable or produced no text — perform manual field verification.")
    else:
        available_weight += 10
        ocr = max(0.0, min(1.0, float(ocr_confidence)))
        if ocr >= 0.80:
            st, pts = "CLEAR", 0.0
            expl = f"Strong OCR confidence ({ocr * 100:.1f}%) via {ocr_engine or 'ocr'}."
        elif ocr >= 0.60:
            st, pts = "UNCERTAIN", 4.0
            expl = f"Moderate OCR confidence ({ocr * 100:.1f}%). Verify key fields manually — low OCR is not fraud."
            next_steps.append("Confirm lower-confidence extracted fields directly against the original image.")
        else:
            st, pts = "UNCERTAIN", 7.0
            expl = f"Low OCR confidence ({ocr * 100:.1f}%), likely due to image quality ({q_grade or 'unknown'}). Not conclusive evidence of tampering."
            reasons.append(expl)
            next_steps.append("Request a higher-resolution scan or manually inspect every field.")
        raw_risk += pts
        factors.append({
            "factor_key": "ocr_confidence",
            "label": "OCR Extraction Confidence",
            "status": st,
            "severity": _severity_from_points(pts),
            "confidence": round(ocr, 3),
            "weight": 10,
            "contribution": round(pts, 1),
            "is_missing_or_unavailable": False,
            "evidence_refs": [f"ocr_engine:{ocr_engine or 'unknown'}"],
            "explanation": expl,
            "recommended_action": "Verify low-confidence fields visually." if st != "CLEAR" else "No action required.",
        })

    # ------------------------------------------------------------------
    # 4. Document Format, Checksum & Expiry Rules (max 15 pts)
    # ------------------------------------------------------------------
    vals = field_validations or {}
    rule_issues: list[str] = []
    rule_checked = 0

    if "aadhaar_verhoeff" in vals:
        rule_checked += 1
        if not vals["aadhaar_verhoeff"].get("valid"):
            rule_issues.append("Extracted Aadhaar number failed UIDAI Verhoeff checksum (check for OCR digit error first).")
    if "pan_format" in vals:
        rule_checked += 1
        if not vals["pan_format"].get("valid"):
            rule_issues.append("Extracted PAN does not match standard format AAAAA9999A.")
    if "mrz" in vals:
        rule_checked += 1
        cd = vals["mrz"].get("check_digits", {})
        if not cd.get("all_valid"):
            rule_issues.append("Passport MRZ check digit mismatch detected.")
    exp_str = (extracted_fields or {}).get("expiry_date")
    exp_dt = _parse_date_any(exp_str)
    if exp_dt is not None:
        rule_checked += 1
        if exp_dt < date.today():
            rule_issues.append(f"Document appears expired ({exp_dt.isoformat()}).")

    if rule_checked == 0:
        factors.append({
            "factor_key": "document_rules",
            "label": "Document Format, Checksum & Expiry Rules",
            "status": "INSUFFICIENT_DATA",
            "severity": "NONE",
            "confidence": None,
            "weight": 10,
            "contribution": 0.0,
            "is_missing_or_unavailable": True,
            "evidence_refs": [],
            "explanation": "No structured checksum/MRZ/expiry field was available to validate.",
            "recommended_action": "Verify document validity period and number format manually.",
        })
    else:
        available_weight += 10
        pts = min(15.0, len(rule_issues) * 8.0)
        raw_risk += pts
        st = "FLAGGED" if rule_issues else "CLEAR"
        expl = "; ".join(rule_issues) if rule_issues else f"All {rule_checked} format/checksum/expiry rule(s) passed."
        factors.append({
            "factor_key": "document_rules",
            "label": "Document Format, Checksum & Expiry Rules",
            "status": st,
            "severity": _severity_from_points(pts),
            "confidence": 0.85,
            "weight": 10,
            "contribution": round(pts, 1),
            "is_missing_or_unavailable": False,
            "evidence_refs": list(vals.keys()) or ["expiry_date"],
            "explanation": expl,
            "recommended_action": "Confirm exact digits on the original document before flagging." if rule_issues else "No action required.",
        })
        if rule_issues:
            reasons.extend(rule_issues)
            next_steps.append("Check document number checksums and validity dates against the original document.")

    # ------------------------------------------------------------------
    # 5. Cross-Document Consistency (contradiction vs uncertainty vs unavailable!)
    # ------------------------------------------------------------------
    cd = cross_document or {}
    cd_summary = cd.get("summary") or {}
    contradictions = int(cd_summary.get("contradictions", len(cd.get("mismatches", []))))
    uncertainties = int(cd_summary.get("extraction_uncertainties", len(cd.get("uncertainties", []))))
    matches = int(cd_summary.get("matches", len(cd.get("matches", []))))

    if not cd.get("performed") or (contradictions == 0 and matches == 0):
        factors.append({
            "factor_key": "cross_document",
            "label": "Cross-Document & Applicant Consistency",
            "status": "UNCERTAIN" if uncertainties > 0 else "INSUFFICIENT_DATA",
            "severity": "NONE",
            "confidence": None,
            "weight": 20,
            "contribution": 0.0,
            "is_missing_or_unavailable": True,
            "evidence_refs": ["cross_document:unavailable"],
            "explanation": (
                f"{uncertainties} field(s) had extraction uncertainty; no decisive cross-document comparison could be completed."
                if uncertainties > 0
                else "Insufficient extracted or supporting document fields for cross-document comparison. Not treated as fraud."
            ),
            "recommended_action": "Request supporting document or manually verify applicant details.",
        })
        if uncertainties > 0:
            next_steps.append("Resolve uncertain cross-document fields by visually inspecting both documents.")
    else:
        available_weight += 20
        pts = min(30.0, contradictions * 15.0)
        raw_risk += pts
        if contradictions > 0:
            st = "FLAGGED"
            expl = f"{contradictions} genuine contradiction(s) detected with adequate OCR confidence ({matches} match(es), {uncertainties} uncertain)."
            reasons.append(expl)
            for m in cd.get("mismatches", [])[:3]:
                reasons.append(m)
            next_steps.append("Inspect highlighted field contradictions side-by-side against original documents.")
        elif uncertainties > 0:
            st = "UNCERTAIN"
            expl = f"{matches} attribute(s) matched; {uncertainties} attribute(s) show extraction uncertainty (not scored as contradiction)."
            next_steps.append("Verify uncertain OCR fields manually.")
        else:
            st = "CLEAR"
            expl = f"All {matches} comparable attribute(s) are consistent across sources."
        factors.append({
            "factor_key": "cross_document",
            "label": "Cross-Document & Applicant Consistency",
            "status": st,
            "severity": _severity_from_points(pts),
            "confidence": 0.86 if contradictions > 0 else 0.78,
            "weight": 20,
            "contribution": round(pts, 1),
            "is_missing_or_unavailable": False,
            "evidence_refs": ["cross_document:field_comparison"],
            "explanation": expl,
            "recommended_action": "Confirm contradictions visually." if contradictions > 0 else "No action required.",
        })

    # ------------------------------------------------------------------
    # 6. Face Verification & Liveness (never treat unavailable as fraud!)
    # ------------------------------------------------------------------
    fr = face_result or {}
    if not fr.get("performed") or fr.get("similarity") is None:
        st_raw = fr.get("status", "NOT_SUBMITTED")
        factors.append({
            "factor_key": "face_verification",
            "label": "Identity / Face Matching & Liveness",
            "status": "UNAVAILABLE" if st_raw != "NOT_SUBMITTED" else "INSUFFICIENT_DATA",
            "severity": "NONE",
            "confidence": None,
            "weight": 15,
            "contribution": 0.0,
            "is_missing_or_unavailable": True,
            "evidence_refs": [f"face:{st_raw}"],
            "explanation": fr.get("notes") or "No selfie submitted or face matching unavailable. Not treated as fraud.",
            "recommended_action": "Request a clear front-facing selfie or perform in-person identity check.",
        })
    else:
        available_weight += 15
        sim = max(0.0, min(1.0, float(fr["similarity"])))
        is_bio_grade = bool(fr.get("biometric_grade", False))
        # Down-weight non-biometric Haar+SSIM heuristic so it cannot single-handedly condemn someone
        scale = 1.0 if is_bio_grade else 0.5
        if sim < 0.45:
            pts = 20.0 * scale
            st = "FLAGGED" if is_bio_grade else "CAUTION"
            expl = f"Face similarity ({sim:.2f}) is below review threshold ({'biometric model' if is_bio_grade else 'heuristic only — human check required'})."
            reasons.append(expl)
            next_steps.append("Perform manual portrait comparison between ID document and selfie.")
        elif sim < 0.62:
            pts = 10.0 * scale
            st = "UNCERTAIN"
            expl = f"Inconclusive face similarity ({sim:.2f}). Subject pose, lighting, or age difference may explain score."
            next_steps.append("Verify portrait visually; request updated photo if unclear.")
        else:
            pts = 0.0
            st = "CLEAR"
            expl = f"Face similarity ({sim:.2f}) meets threshold ({'biometric model' if is_bio_grade else 'heuristic candidate only'})."

        raw_risk += pts
        factors.append({
            "factor_key": "face_verification",
            "label": "Identity / Face Matching & Liveness",
            "status": st,
            "severity": _severity_from_points(pts),
            "confidence": 0.80 if is_bio_grade else 0.40,
            "weight": 15,
            "contribution": round(pts, 1),
            "is_missing_or_unavailable": False,
            "evidence_refs": [f"face:{fr.get('provider', 'unknown')}"],
            "explanation": expl,
            "recommended_action": "Complete manual portrait verification." if st != "CLEAR" else "No additional portrait action needed.",
        })

    # ------------------------------------------------------------------
    # 7. Authorized Government Source Verification (truthful — unconfigured != fraud!)
    # ------------------------------------------------------------------
    src = authorized_source or {}
    src_status = str(src.get("status", "NOT_CONFIGURED")).upper()
    if src_status in {"SUCCESS", "VERIFIED"} and src.get("verified") is True:
        available_weight += 10
        factors.append({
            "factor_key": "authorized_source",
            "label": f"Authorized Source ({src.get('provider', 'External Registry')})",
            "status": "CLEAR",
            "severity": "NONE",
            "confidence": 0.96,
            "weight": 10,
            "contribution": 0.0,
            "is_missing_or_unavailable": False,
            "evidence_refs": [f"source_ref:{src.get('reference') or 'authenticated'}"],
            "explanation": src.get("message") or "Verified against authenticated external registry response.",
            "recommended_action": "No action required.",
        })
    elif src_status == "MISMATCH":
        available_weight += 10
        pts = 25.0
        raw_risk += pts
        expl = src.get("message") or "Authorized registry returned a record mismatch."
        reasons.append(expl)
        next_steps.append("Investigate authorized-source record mismatch and obtain issuing-authority confirmation.")
        factors.append({
            "factor_key": "authorized_source",
            "label": f"Authorized Source ({src.get('provider', 'External Registry')})",
            "status": "FLAGGED",
            "severity": _severity_from_points(pts),
            "confidence": 0.95,
            "weight": 10,
            "contribution": round(pts, 1),
            "is_missing_or_unavailable": False,
            "evidence_refs": [f"source_ref:{src.get('reference') or 'mismatch'}"],
            "explanation": expl,
            "recommended_action": "Escalate to senior officer and verify with issuing authority.",
        })
    else:
        factors.append({
            "factor_key": "authorized_source",
            "label": f"Authorized Source ({src.get('provider', 'DigiLocker')})",
            "status": "UNAVAILABLE",
            "severity": "NONE",
            "confidence": None,
            "weight": 10,
            "contribution": 0.0,
            "is_missing_or_unavailable": True,
            "evidence_refs": [f"source_status:{src_status}"],
            "explanation": (
                src.get("message")
                or f"Authorized-source verification status: {src_status}. Unavailable integrations are NOT treated as fraud."
            ),
            "recommended_action": "Verify against issuing authority through official portal if required by policy.",
        })

    # ------------------------------------------------------------------
    # 8. Validated ML Second Opinion (advisory only — does not override rules)
    # ------------------------------------------------------------------
    ml = learned_prediction or {}
    if ml and ml.get("status") == "predicted":
        ml_cls = str(ml.get("classification", ""))
        ml_conf = ml.get("confidence")
        factors.append({
            "factor_key": "ml_prediction",
            "label": f"Validated ML Model ({ml.get('version', 'active')})",
            "status": "CAUTION" if ml_cls in {"HIGH_RISK", "MISMATCH_DETECTED", "REJECTED"} else "CLEAR",
            "severity": "LOW" if ml_cls in {"HIGH_RISK", "MISMATCH_DETECTED", "REJECTED"} else "NONE",
            "confidence": ml_conf,
            "weight": 0,
            "contribution": 0.0,
            "is_missing_or_unavailable": False,
            "evidence_refs": [f"model:{ml.get('version')}"],
            "explanation": (
                f"Active ML classifier suggested '{ml_cls}'"
                + (f" ({ml_conf * 100:.1f}% confidence)." if ml_conf is not None else ".")
                + " Advisory second opinion only."
            ),
            "recommended_action": "Consider alongside documented evidence factors.",
        })
    else:
        factors.append({
            "factor_key": "ml_prediction",
            "label": "Validated ML Second Opinion",
            "status": "UNAVAILABLE",
            "severity": "NONE",
            "confidence": None,
            "weight": 0,
            "contribution": 0.0,
            "is_missing_or_unavailable": True,
            "evidence_refs": [],
            "explanation": ml.get("reason") or "No active validated ML model is deployed. Rule-based evidence assessment applied.",
            "recommended_action": "Collect reviewed & validated cases before activating a learned classifier.",
        })

    # ------------------------------------------------------------------
    # Final Score & Classification (Explicit INSUFFICIENT_EVIDENCE state!)
    # ------------------------------------------------------------------
    coverage = round(min(1.0, available_weight / total_possible_weight), 3)
    coverage_pct = round(coverage * 100, 1)
    risk_score = int(max(0, min(100, round(raw_risk))))

    # If coverage is very low AND no concrete high-severity red flags were observed -> INSUFFICIENT_EVIDENCE
    flagged_count = sum(1 for f in factors if f["status"] == "FLAGGED")
    if coverage_pct < 38.0 and flagged_count == 0:
        classification = "INSUFFICIENT_EVIDENCE"
        if not next_steps:
            next_steps.append("Collect clearer document scans, supporting ID, or authorized verification before making a determination.")
    elif risk_score > 65 or (flagged_count >= 2 and risk_score >= 45):
        classification = "HIGH_RISK"
    elif risk_score >= 28 or flagged_count >= 1 or any(f["status"] == "UNCERTAIN" for f in factors):
        classification = "REVIEW_REQUIRED"
    else:
        classification = "LOW_RISK"

    if not next_steps:
        if classification == "LOW_RISK":
            next_steps.append("No major anomalies detected; authorized officer may verify and record final decision.")
        else:
            next_steps.append("Assign to authorized reviewer for manual document inspection.")

    # Deduplicate next steps preserving order
    seen = set()
    unique_steps = []
    for s in next_steps:
        if s not in seen:
            seen.add(s)
            unique_steps.append(s)

    return {
        "risk_score": risk_score,
        "classification": classification,
        "evidence_coverage": coverage,
        "evidence_coverage_pct": coverage_pct,
        "flagged_factor_count": flagged_count,
        "unavailable_factor_count": sum(1 for f in factors if f["is_missing_or_unavailable"]),
        "factors": factors,
        "recommended_next_steps": unique_steps,
        "explanations": {
            "anomaly_score": anomaly_score,
            "ocr_confidence": ocr_confidence,
            "face_similarity": fr.get("similarity"),
            "cross_document": cross_document,
            "evidence_coverage_pct": coverage_pct,
            "reasons": reasons,
            "note": (
                "Evidence-based decision-support assessment. Missing data and unavailable external "
                "services are never treated as evidence of fraud. Final decisions require authorized human review."
            ),
        },
    }


def score(
    ocr_confidence,
    anomaly_score,
    face_similarity,
    cross_document=None,
):
    """Legacy-compatible wrapper delegating to assess_risk()."""
    fr = None
    if face_similarity is not None:
        fr = {"performed": True, "similarity": face_similarity, "biometric_grade": False, "provider": "legacy"}
    return assess_risk(
        ocr_confidence=ocr_confidence,
        ocr_engine="legacy" if ocr_confidence is not None else "unavailable",
        anomaly_score=anomaly_score,
        cross_document=cross_document,
        face_result=fr,
    )
