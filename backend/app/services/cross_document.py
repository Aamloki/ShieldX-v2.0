from __future__ import annotations

import re
from datetime import datetime
from difflib import SequenceMatcher
from typing import Any

# Common OCR character confusion pairs
_CONFUSABLE_MAP = str.maketrans({
    "o": "0",
    "q": "0",
    "i": "1",
    "l": "1",
    "s": "5",
    "b": "8",
    "z": "2",
    "g": "9",
})

_HONORIFICS = {"mr", "mrs", "ms", "miss", "dr", "shri", "smt", "kumari", "prof", "md"}

# Status constants
MATCH = "MATCH"
FUZZY_MATCH = "FUZZY_MATCH"
EXTRACTION_UNCERTAINTY = "EXTRACTION_UNCERTAINTY"
CONTRADICTION = "CONTRADICTION"
UNAVAILABLE = "UNAVAILABLE"


def _norm_basic(val: Any) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val).strip().lower())


def _norm_name(val: Any) -> tuple[str, list[str]]:
    s = re.sub(r"[^a-z\s\u0900-\u0D7F]+", " ", _norm_basic(val))
    tokens = [t for t in s.split() if t and t not in _HONORIFICS]
    return " ".join(tokens), tokens


def _parse_dob(val: Any) -> tuple[str | None, int | None, bool]:
    """Return (iso_yyyy_mm_dd_or_None, year_or_None, is_year_only)."""
    s = _norm_basic(val)
    if not s:
        return None, None, False
    if re.fullmatch(r"(19|20)\d{2}", s):
        return None, int(s), True
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d", "%d %b %Y", "%d %B %Y"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime("%Y-%m-%d"), dt.year, False
        except ValueError:
            continue
    # Fallback: try MM/DD/YYYY if DD/MM failed
    try:
        dt = datetime.strptime(s, "%m/%d/%Y")
        return dt.strftime("%Y-%m-%d"), dt.year, False
    except ValueError:
        pass
    ym = re.search(r"((?:19|20)\d{2})", s)
    return None, int(ym.group(1)) if ym else None, False


def _norm_doc_num(val: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", _norm_basic(val))


def _confusable_norm(val: str) -> str:
    return val.translate(_CONFUSABLE_MAP)


def _address_tokens(val: Any) -> tuple[set[str], str | None]:
    s = _norm_basic(val)
    pin_m = re.search(r"\b([1-9][0-9]{5})\b", s)
    pin = pin_m.group(1) if pin_m else None
    stop = {"road", "rd", "street", "st", "lane", "ln", "near", "opp", "floor", "po", "dist", "district", "india", "the", "of"}
    toks = {t for t in re.findall(r"[a-z0-9\u0900-\u0D7F]+", s) if len(t) > 1 and t not in stop}
    return toks, pin


def _get_field_conf(conf_map: dict[str, Any] | None, key: str) -> float | None:
    if not conf_map or key not in conf_map:
        return None
    meta = conf_map.get(key)
    if isinstance(meta, dict):
        return meta.get("confidence")
    if isinstance(meta, (int, float)):
        return float(meta)
    return None


def _compare_pair(
    *,
    scope: str,
    field_key: str,
    label: str,
    val_a: Any,
    val_b: Any,
    conf_a: float | None = None,
    conf_b: float | None = None,
    box_a: list[int] | None = None,
    box_b: list[int] | None = None,
    ocr_uncertainty_threshold: float = 0.65,
) -> dict[str, Any]:
    raw_a = "" if val_a is None else str(val_a).strip()
    raw_b = "" if val_b is None else str(val_b).strip()

    base = {
        "scope": scope,  # applicant_vs_primary | primary_vs_supporting
        "field": field_key,
        "label": label,
        "source_a_value": raw_a or None,
        "source_b_value": raw_b or None,
        "source_a_confidence": round(conf_a, 3) if conf_a is not None else None,
        "source_b_confidence": round(conf_b, 3) if conf_b is not None else None,
        "source_a_box": box_a,
        "source_b_box": box_b,
    }

    if not raw_a or not raw_b:
        return {
            **base,
            "status": UNAVAILABLE,
            "similarity": None,
            "is_contradiction": False,
            "is_uncertainty": False,
            "note": "Field missing from one or both sources; not treated as fraud.",
        }

    low_conf = (
        (conf_a is not None and conf_a < ocr_uncertainty_threshold)
        or (conf_b is not None and conf_b < ocr_uncertainty_threshold)
    )

    # 1. Name comparison (token-order invariant + initials + fuzzy)
    if field_key == "name":
        na, ta = _norm_name(raw_a)
        nb, tb = _norm_name(raw_b)
        if na == nb and na:
            return {**base, "status": MATCH, "similarity": 1.0, "is_contradiction": False, "is_uncertainty": False, "note": "Exact normalized name match."}
        if ta and tb and sorted(ta) == sorted(tb):
            return {**base, "status": FUZZY_MATCH, "similarity": 0.96, "is_contradiction": False, "is_uncertainty": False, "note": "Same name tokens in different order."}
        ratio = SequenceMatcher(None, na, nb).ratio()
        if ratio >= 0.84:
            return {**base, "status": FUZZY_MATCH, "similarity": round(ratio, 3), "is_contradiction": False, "is_uncertainty": low_conf, "note": f"Minor spelling/OCR variation ({ratio * 100:.0f}% similarity)."}
        if ratio >= 0.65 and low_conf:
            return {**base, "status": EXTRACTION_UNCERTAINTY, "similarity": round(ratio, 3), "is_contradiction": False, "is_uncertainty": True, "note": "Partial name match with low OCR confidence — manual visual check recommended."}
        # Different scripts (e.g., Devanagari vs Latin) -> uncertainty, NOT contradiction
        scripts_a = any(0x0900 <= ord(c) <= 0x0D7F for c in raw_a)
        scripts_b = any(0x0900 <= ord(c) <= 0x0D7F for c in raw_b)
        if scripts_a != scripts_b:
            return {**base, "status": EXTRACTION_UNCERTAINTY, "similarity": None, "is_contradiction": False, "is_uncertainty": True, "note": "Cross-script comparison requires transliteration or human verification."}
        if low_conf:
            return {**base, "status": EXTRACTION_UNCERTAINTY, "similarity": round(ratio, 3), "is_contradiction": False, "is_uncertainty": True, "note": "Name mismatch accompanied by low OCR confidence — verify against original document."}
        return {**base, "status": CONTRADICTION, "similarity": round(ratio, 3), "is_contradiction": True, "is_uncertainty": False, "note": f"Significant name contradiction ({ratio * 100:.0f}% similarity) with acceptable extraction confidence."}

    # 2. Date of Birth comparison
    if field_key == "date_of_birth":
        iso_a, yr_a, yonly_a = _parse_dob(raw_a)
        iso_b, yr_b, yonly_b = _parse_dob(raw_b)
        if iso_a and iso_b and iso_a == iso_b:
            return {**base, "status": MATCH, "similarity": 1.0, "is_contradiction": False, "is_uncertainty": False, "note": "Exact date of birth match."}
        if (yonly_a or yonly_b) and yr_a and yr_b and yr_a == yr_b:
            return {**base, "status": FUZZY_MATCH, "similarity": 0.9, "is_contradiction": False, "is_uncertainty": False, "note": "Birth year matches (one document displays year of birth only)."}
        if low_conf:
            return {**base, "status": EXTRACTION_UNCERTAINTY, "similarity": 0.0, "is_contradiction": False, "is_uncertainty": True, "note": "Date of birth differs, but OCR confidence is low — inspect original document."}
        # Check day/month transposition (common format ambiguity DD/MM vs MM/DD)
        if iso_a and iso_b and iso_a[:4] == iso_b[:4] and iso_a[5:7] == iso_b[8:10] and iso_a[8:10] == iso_b[5:7]:
            return {**base, "status": EXTRACTION_UNCERTAINTY, "similarity": 0.85, "is_contradiction": False, "is_uncertainty": True, "note": "Possible DD/MM vs MM/DD date format transposition — confirm visually."}
        return {**base, "status": CONTRADICTION, "similarity": 0.0, "is_contradiction": True, "is_uncertainty": False, "note": "Date of birth contradiction across sources."}

    # 3. Document Number comparison
    if field_key == "document_number":
        da, db = _norm_doc_num(raw_a), _norm_doc_num(raw_b)
        if da == db and da:
            return {**base, "status": MATCH, "similarity": 1.0, "is_contradiction": False, "is_uncertainty": False, "note": "Exact document identifier match."}
        if _confusable_norm(da) == _confusable_norm(db) and da:
            return {**base, "status": EXTRACTION_UNCERTAINTY, "similarity": 0.92, "is_contradiction": False, "is_uncertainty": True, "note": "Difference matches common OCR character confusion (e.g., O/0, I/1, S/5, B/8)."}
        ratio = SequenceMatcher(None, da, db).ratio()
        if low_conf:
            return {**base, "status": EXTRACTION_UNCERTAINTY, "similarity": round(ratio, 3), "is_contradiction": False, "is_uncertainty": True, "note": "Identifier mismatch with low OCR confidence — verify manually."}
        return {**base, "status": CONTRADICTION, "similarity": round(ratio, 3), "is_contradiction": True, "is_uncertainty": False, "note": "Document number contradiction detected."}

    # 4. Address comparison
    if field_key == "address":
        tok_a, pin_a = _address_tokens(raw_a)
        tok_b, pin_b = _address_tokens(raw_b)
        union = tok_a | tok_b
        jaccard = (len(tok_a & tok_b) / len(union)) if union else 0.0
        if jaccard >= 0.72 and (not pin_a or not pin_b or pin_a == pin_b):
            return {**base, "status": MATCH, "similarity": round(jaccard, 3), "is_contradiction": False, "is_uncertainty": False, "note": "Addresses match strongly."}
        if jaccard >= 0.45 or (pin_a and pin_b and pin_a == pin_b):
            return {**base, "status": FUZZY_MATCH, "similarity": round(jaccard, 3), "is_contradiction": False, "is_uncertainty": low_conf, "note": "Addresses overlap significantly (formatting or partial extraction difference)."}
        if low_conf:
            return {**base, "status": EXTRACTION_UNCERTAINTY, "similarity": round(jaccard, 3), "is_contradiction": False, "is_uncertainty": True, "note": "Low address overlap with reduced OCR confidence — inspect original document."}
        return {**base, "status": CONTRADICTION, "similarity": round(jaccard, 3), "is_contradiction": True, "is_uncertainty": False, "note": "Addresses differ materially (PIN/locality mismatch)."}

    # Generic comparison
    na, nb = _norm_basic(raw_a), _norm_basic(raw_b)
    if na == nb:
        return {**base, "status": MATCH, "similarity": 1.0, "is_contradiction": False, "is_uncertainty": False, "note": "Exact match."}
    if low_conf:
        return {**base, "status": EXTRACTION_UNCERTAINTY, "similarity": round(SequenceMatcher(None, na, nb).ratio(), 3), "is_contradiction": False, "is_uncertainty": True, "note": "Difference with low OCR confidence."}
    return {**base, "status": CONTRADICTION, "similarity": round(SequenceMatcher(None, na, nb).ratio(), 3), "is_contradiction": True, "is_uncertainty": False, "note": "Value contradiction."}


def compare_documents(
    primary_fields: dict[str, Any] | None,
    supporting_fields: dict[str, Any] | None = None,
    applicant_fields: dict[str, Any] | None = None,
    *,
    primary_field_confidences: dict[str, Any] | None = None,
    supporting_field_confidences: dict[str, Any] | None = None,
) -> dict[str, Any]:
    primary_fields = primary_fields or {}
    supporting_fields = supporting_fields or {}
    applicant_fields = applicant_fields or {}

    comparisons: list[dict[str, Any]] = []
    matches: list[str] = []
    mismatches: list[str] = []
    uncertainties: list[str] = []
    unavailable: list[str] = []

    def _box(conf_map: dict[str, Any] | None, key: str):
        if conf_map and isinstance(conf_map.get(key), dict):
            return conf_map[key].get("box")
        return None

    # 1. Applicant vs Primary Document
    for label, key in (
        ("Applicant Name", "name"),
        ("Applicant Date of Birth", "date_of_birth"),
        ("Applicant Document Number", "document_number"),
        ("Applicant Gender", "gender"),
        ("Applicant Address", "address"),
    ):
        if not _norm_basic(applicant_fields.get(key)):
            continue
        row = _compare_pair(
            scope="applicant_vs_primary",
            field_key=key,
            label=label,
            val_a=applicant_fields.get(key),
            val_b=primary_fields.get(key),
            conf_a=1.0,
            conf_b=_get_field_conf(primary_field_confidences, key),
            box_b=_box(primary_field_confidences, key),
        )
        comparisons.append(row)

    # 2. Primary Document vs Supporting Document
    has_supporting = bool(supporting_fields)
    if has_supporting:
        for label, key in (
            ("Cross-Doc Name", "name"),
            ("Cross-Doc Date of Birth", "date_of_birth"),
            ("Cross-Doc Gender", "gender"),
            ("Cross-Doc Address", "address"),
        ):
            row = _compare_pair(
                scope="primary_vs_supporting",
                field_key=key,
                label=label,
                val_a=primary_fields.get(key),
                val_b=supporting_fields.get(key),
                conf_a=_get_field_conf(primary_field_confidences, key),
                conf_b=_get_field_conf(supporting_field_confidences, key),
                box_a=_box(primary_field_confidences, key),
                box_b=_box(supporting_field_confidences, key),
            )
            comparisons.append(row)
        # Only compare document number across different docs when they are expected to share a linkage
        if primary_fields.get("document_number") and supporting_fields.get("document_number"):
            row = _compare_pair(
                scope="primary_vs_supporting",
                field_key="document_number",
                label="Cross-Doc Identifier Linkage",
                val_a=primary_fields.get("document_number"),
                val_b=supporting_fields.get("document_number"),
                conf_a=_get_field_conf(primary_field_confidences, "document_number"),
                conf_b=_get_field_conf(supporting_field_confidences, "document_number"),
                box_a=_box(primary_field_confidences, "document_number"),
                box_b=_box(supporting_field_confidences, "document_number"),
            )
            # Different government ID types naturally have different numbers (e.g. Aadhaar vs PAN)
            if row["status"] == CONTRADICTION:
                p_type = (primary_fields.get("detected_document_type") or "").lower()
                s_type = (supporting_fields.get("detected_document_type") or "").lower()
                if p_type and s_type and p_type != s_type:
                    row["status"] = UNAVAILABLE
                    row["is_contradiction"] = False
                    row["note"] = f"Different ID types ({p_type} vs {s_type}) carry independent identifier numbers."
            comparisons.append(row)

    for row in comparisons:
        st = row["status"]
        if st in {MATCH, FUZZY_MATCH}:
            tag = "exact" if st == MATCH else "fuzzy"
            matches.append(f"{row['label']} ({tag})")
        elif st == CONTRADICTION:
            mismatches.append(
                f"{row['label']} contradiction — '{row['source_a_value']}' vs '{row['source_b_value']}'"
            )
        elif st == EXTRACTION_UNCERTAINTY:
            uncertainties.append(f"{row['label']} uncertain — {row['note']}")
        else:
            unavailable.append(f"{row['label']} — {row['note']}")

    decisive_count = len(matches) + len(mismatches)
    if decisive_count == 0:
        score = None
        classification = "Insufficient Evidence" if (uncertainties or unavailable) else "Not Performed"
    else:
        score = round((len(matches) / decisive_count) * 100)
        if len(mismatches) == 0 and not uncertainties:
            classification = "Consistent"
        elif len(mismatches) == 0 and uncertainties:
            classification = "Review Uncertainty"
        elif score >= 50:
            classification = "Partial Discrepancy"
        else:
            classification = "Contradiction Detected"

    return {
        "performed": bool(comparisons),
        "supporting_document_provided": has_supporting,
        "score": score,
        "classification": classification,
        "matches": matches,
        "mismatches": mismatches,
        "uncertainties": uncertainties,
        "unavailable": unavailable,
        "comparisons": comparisons,
        "summary": {
            "total_checks": len(comparisons),
            "matches": len(matches),
            "contradictions": len(mismatches),
            "extraction_uncertainties": len(uncertainties),
            "unavailable": len(unavailable),
        },
    }
