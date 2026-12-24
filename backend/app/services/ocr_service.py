from __future__ import annotations

import re
import shutil
from typing import Any

import numpy as np
from PIL import Image

from ..core.config import settings
from .paddle_ocr_service import is_paddle_available, run_paddle_ocr
from .preprocess import extract_pdf_text_layer
from .sarvam_service import is_sarvam_available, run_sarvam_digitise

try:
    import cv2  # type: ignore
except Exception:
    cv2 = None

try:
    import pytesseract  # type: ignore
    from pytesseract import Output  # type: ignore

    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    TESSERACT_IMPORTED = True
except Exception:
    pytesseract = None
    Output = None
    TESSERACT_IMPORTED = False


def get_ocr_capabilities() -> dict[str, Any]:
    tess_bin = bool(shutil.which("tesseract") or (settings.tesseract_cmd and shutil.which(settings.tesseract_cmd)))
    installed_langs: list[str] = []
    if TESSERACT_IMPORTED and tess_bin and pytesseract is not None:
        try:
            installed_langs = sorted(pytesseract.get_languages(config=""))
        except Exception:
            installed_langs = []
    return {
        "paddle_ocr_installed": is_paddle_available() and settings.paddle_ocr_enabled,
        "tesseract_available": TESSERACT_IMPORTED and tess_bin,
        "tesseract_languages": installed_langs,
        "sarvam_configured": is_sarvam_available(),
        "supported_indian_languages": [
            {"code": "eng", "label": "English"},
            {"code": "hin", "label": "Hindi (हिन्दी)"},
            {"code": "ben", "label": "Bengali (বাংলা)"},
            {"code": "tam", "label": "Tamil (தமிழ்)"},
            {"code": "tel", "label": "Telugu (తెలుగు)"},
            {"code": "mar", "label": "Marathi (मराठी)"},
            {"code": "guj", "label": "Gujarati (ગુજરાતી)"},
            {"code": "kan", "label": "Kannada (ಕನ್ನಡ)"},
            {"code": "mal", "label": "Malayalam (മലയാളം)"},
            {"code": "pan", "label": "Punjabi (ਪੰਜਾਬੀ)"},
            {"code": "ori", "label": "Odia (ଓଡ଼ିଆ)"},
        ],
    }


# ---------------------------------------------------------------------------
# Unicode Script Detection (Indian scripts + Latin)
# ---------------------------------------------------------------------------

SCRIPT_RANGES: list[tuple[str, int, int]] = [
    ("Latin", 0x0041, 0x007A),
    ("Devanagari", 0x0900, 0x097F),
    ("Bengali", 0x0980, 0x09FF),
    ("Gurmukhi", 0x0A00, 0x0A7F),
    ("Gujarati", 0x0A80, 0x0AFF),
    ("Odia", 0x0B00, 0x0B7F),
    ("Tamil", 0x0B80, 0x0BFF),
    ("Telugu", 0x0C00, 0x0C7F),
    ("Kannada", 0x0C80, 0x0CFF),
    ("Malayalam", 0x0D00, 0x0D7F),
]


def detect_scripts(text: str) -> list[str]:
    counts: dict[str, int] = {}
    for ch in text:
        cp = ord(ch)
        for name, lo, hi in SCRIPT_RANGES:
            if lo <= cp <= hi:
                counts[name] = counts.get(name, 0) + 1
                break
    return [k for k, v in sorted(counts.items(), key=lambda item: -item[1]) if v > 0]


# ---------------------------------------------------------------------------
# Document Format & Checksum Validators
# ---------------------------------------------------------------------------

# Verhoeff checksum tables (used by UIDAI Aadhaar)
_VERHOEFF_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_VERHOEFF_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]


def verify_verhoeff(number: str) -> bool:
    digits = re.sub(r"\D", "", number or "")
    if len(digits) != 12 or digits[0] in {"0", "1"}:
        return False
    c = 0
    for i, item in enumerate(reversed(digits)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][int(item)]]
    return c == 0


def validate_pan_format(pan: str) -> dict[str, Any]:
    clean = re.sub(r"\s+", "", (pan or "").upper())
    ok = bool(re.fullmatch(r"[A-Z]{5}[0-9]{4}[A-Z]", clean))
    entity_map = {
        "P": "Individual",
        "C": "Company",
        "H": "Hindu Undivided Family (HUF)",
        "F": "Firm / LLP",
        "A": "Association of Persons",
        "T": "Trust",
        "G": "Government",
    }
    return {
        "valid": ok,
        "normalized": clean if ok else None,
        "entity_type": entity_map.get(clean[3], "Other") if ok else None,
    }


def validate_indian_passport_format(passport_no: str) -> bool:
    return bool(re.fullmatch(r"[A-Z][0-9]{7}", re.sub(r"\s+", "", (passport_no or "").upper())))


def validate_epic_format(epic: str) -> bool:
    return bool(re.fullmatch(r"[A-Z]{3}[0-9]{7}", re.sub(r"\s+", "", (epic or "").upper())))


def validate_indian_dl_format(dl: str) -> bool:
    clean = re.sub(r"[\s\-]+", "", (dl or "").upper())
    return bool(re.fullmatch(r"[A-Z]{2}[0-9]{2}[0-9A-Z]{9,13}", clean))


def _mrz_check_digit(value: str) -> int:
    weights = (7, 3, 1)
    total = 0
    for i, ch in enumerate(value.upper()):
        if "0" <= ch <= "9":
            v = ord(ch) - ord("0")
        elif "A" <= ch <= "Z":
            v = ord(ch) - ord("A") + 10
        else:
            v = 0
        total += v * weights[i % 3]
    return total % 10


def parse_passport_mrz(text: str) -> dict[str, Any] | None:
    """Parse TD3 (2x44 char) Passport MRZ when present and verify check digits."""
    candidates = [re.sub(r"\s+", "", ln).upper() for ln in text.splitlines() if "<" in ln]
    lines = [c for c in candidates if 42 <= len(c) <= 46]
    if len(lines) < 2:
        return None
    l1, l2 = lines[-2].ljust(44, "<")[:44], lines[-1].ljust(44, "<")[:44]
    if not l1.startswith("P"):
        return None
    try:
        issuing_country = l1[2:5].replace("<", "")
        name_parts = l1[5:].split("<<", 1)
        surname = name_parts[0].replace("<", " ").strip()
        given = name_parts[1].replace("<", " ").strip() if len(name_parts) > 1 else ""
        full_name = " ".join(p for p in (given, surname) if p).strip()

        passport_no = l2[0:9].replace("<", "")
        passport_cd_ok = str(_mrz_check_digit(l2[0:9])) == l2[9]
        nationality = l2[10:13].replace("<", "")
        dob_raw = l2[13:19]
        dob_cd_ok = str(_mrz_check_digit(dob_raw)) == l2[19]
        sex = {"M": "Male", "F": "Female", "X": "Unspecified"}.get(l2[20], l2[20])
        exp_raw = l2[21:27]
        exp_cd_ok = str(_mrz_check_digit(exp_raw)) == l2[27]

        dob_fmt = None
        if dob_raw.isdigit():
            yy, mm, dd = int(dob_raw[:2]), dob_raw[2:4], dob_raw[4:6]
            year = 1900 + yy if yy > 30 else 2000 + yy
            dob_fmt = f"{year}-{mm}-{dd}"
        exp_fmt = None
        if exp_raw.isdigit():
            yy, mm, dd = int(exp_raw[:2]), exp_raw[2:4], exp_raw[4:6]
            exp_fmt = f"{2000 + yy}-{mm}-{dd}"

        return {
            "mrz_detected": True,
            "full_name": full_name or None,
            "passport_number": passport_no or None,
            "issuing_country": issuing_country or None,
            "nationality": nationality or None,
            "date_of_birth": dob_fmt,
            "expiry_date": exp_fmt,
            "gender": sex,
            "check_digits": {
                "passport_number_valid": passport_cd_ok,
                "dob_valid": dob_cd_ok,
                "expiry_valid": exp_cd_ok,
                "all_valid": passport_cd_ok and dob_cd_ok and exp_cd_ok,
            },
        }
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Helpers & Structured Field Extraction
# ---------------------------------------------------------------------------

def image_to_pil(img_cv: np.ndarray) -> Image.Image:
    if cv2 is not None:
        return Image.fromarray(cv2.cvtColor(img_cv, cv2.COLOR_BGR2RGB))
    return Image.fromarray(img_cv[:, :, ::-1].astype(np.uint8))


def normalize_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_indic_digits(text: str) -> str:
    out = []
    for ch in text:
        if ch.isdigit() and not ch.isascii():
            import unicodedata
            try:
                out.append(str(unicodedata.digit(ch)))
                continue
            except Exception:
                pass
        out.append(ch)
    return "".join(out)


def extract_aadhaar_number(text: str) -> str | None:
    t = normalize_indic_digits(text)
    for pattern in (
        r"\b([2-9]\d{3})\s+(\d{4})\s+(\d{4})\b",
        r"\b([2-9]\d{3})-(\d{4})-(\d{4})\b",
        r"\b([2-9]\d{11})\b",
    ):
        match = re.search(pattern, t)
        if match:
            digits = "".join(match.groups())
            if len(digits) == 12:
                return digits
    return None


def extract_pan_number(text: str) -> str | None:
    match = re.search(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", text.upper())
    return match.group(1) if match else None


def extract_passport_number(text: str) -> str | None:
    # Avoid accidentally matching words followed by random numbers; prefer labelled matches first
    labeled = re.search(r"(?:passport\s*(?:no|number|#)?\s*[:\-]?\s*)([A-Z][0-9]{7})\b", text, re.IGNORECASE)
    if labeled:
        return labeled.group(1).upper()
    m = re.search(r"\b([A-PR-WY][0-9]{7})\b", text.upper())
    return m.group(1) if m else None


def extract_epic_number(text: str) -> str | None:
    match = re.search(r"\b([A-Z]{3}[0-9]{7})\b", text.upper())
    return match.group(1) if match else None


def extract_dl_number(text: str) -> str | None:
    labeled = re.search(r"(?:DL\s*No\.?|Licence\s*No\.?|License\s*No\.?)\s*[:\-]?\s*([A-Z]{2}[\s\-]?[0-9]{2}[\s\-]?[0-9]{4}[\s\-]?[0-9]{7}|[A-Z]{2}[0-9]{13})", text, re.IGNORECASE)
    if labeled:
        return re.sub(r"[\s\-]+", "", labeled.group(1).upper())
    m = re.search(r"\b([A-Z]{2}[0-9]{2}\s?[0-9]{4}\s?[0-9]{7})\b", text.upper())
    return re.sub(r"\s+", "", m.group(1)) if m else None


def extract_pin_code(text: str) -> str | None:
    t = normalize_indic_digits(text)
    m = re.search(r"\b([1-9][0-9]{5})\b", t)
    return m.group(1) if m else None


def is_reasonable_name(value: str | None) -> bool:
    if not value:
        return False
    value = value.strip()
    if len(value) < 3 or len(value) > 80:
        return False
    words = value.split()
    if not (1 <= len(words) <= 5):
        return False
    # Allow Latin + Indic letters, spaces, dots, hyphens, apostrophes
    return not any(ch.isdigit() for ch in value) and not re.search(r"[@#$%^&*_=+<>?/\\|{}[\]]", value)


def extract_names(lines: list[str]) -> tuple[str | None, str | None]:
    """Extract (primary_name, local_script_name) preferring Latin/English for primary when both exist."""
    latin_labels = ("full name", "name", "naam")
    indic_labels = ("नाम", "নাম", "பெயர்", "పేరు", "ಹೆಸರು", "പേര്", "નામ", "ਨਾਮ")
    latin_cand: str | None = None
    indic_cand: str | None = None

    for idx, line in enumerate(lines):
        clean = line.strip()
        lower = clean.lower()
        for label in latin_labels:
            if lower.startswith(label):
                cand = re.sub(rf"^{re.escape(label)}\s*[:\-]?\s*", "", clean, flags=re.IGNORECASE).strip()
                if is_reasonable_name(cand) and not latin_cand:
                    latin_cand = cand
                elif not cand and idx + 1 < len(lines) and is_reasonable_name(lines[idx + 1]) and not latin_cand:
                    latin_cand = lines[idx + 1].strip()
        for label in indic_labels:
            if clean.startswith(label):
                cand = re.sub(rf"^{re.escape(label)}\s*[:\-]?\s*", "", clean).strip()
                if is_reasonable_name(cand) and not indic_cand:
                    indic_cand = cand
                elif not cand and idx + 1 < len(lines) and is_reasonable_name(lines[idx + 1]) and not indic_cand:
                    indic_cand = lines[idx + 1].strip()
        if "name:" in lower and not latin_cand:
            cand = clean.split(":", 1)[1].strip()
            if is_reasonable_name(cand):
                latin_cand = cand

    if not latin_cand and not indic_cand:
        excluded = {
            "aadhaar", "aadhar", "male", "female", "india", "government", "govt", "address",
            "dob", "date", "birth", "year", "your", "income", "tax", "department", "permanent",
            "account", "number", "card", "election", "commission", "driving", "licence", "license",
            "passport", "republic", "unique", "identification", "authority", "father", "mother",
            "valid", "signature", "issue", "expiry", "citizen", "ministry", "union",
        }
        for line in lines:
            cand = line.strip()
            words = cand.split()
            if 2 <= len(words) <= 4 and all(re.fullmatch(r"[A-Za-z.'-]+", w) for w in words):
                if not any(w.lower().strip(".") in excluded for w in words):
                    latin_cand = cand
                    break

    primary = latin_cand or indic_cand
    local_name = indic_cand if (indic_cand and indic_cand != primary) else None
    return primary, local_name


def extract_name(lines: list[str]) -> str | None:
    primary, _ = extract_names(lines)
    return primary


def extract_father_name(lines: list[str]) -> str | None:
    for idx, line in enumerate(lines):
        m = re.match(r"^(?:father(?:'s)?\s*name|s/o|d/o|c/o|w/o)\s*[:\-]?\s*(.*)$", line.strip(), re.IGNORECASE)
        if m:
            cand = m.group(1).strip()
            if is_reasonable_name(cand):
                return cand
            if idx + 1 < len(lines) and is_reasonable_name(lines[idx + 1]):
                return lines[idx + 1].strip()
    return None


def extract_gender(text: str) -> str | None:
    lower = text.lower()
    if re.search(r"\btransgender\b", lower):
        return "Transgender"
    if re.search(r"\bfemale\b|महिला|মহিলা|பெண்|మహిళ", text, re.IGNORECASE):
        return "Female"
    if re.search(r"\bmale\b|पुरुष|পুরুষ|ஆண்|పురుషుడు", text, re.IGNORECASE):
        return "Male"
    return None


_DATE_TOKEN = (
    r"(?:\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{4}"
    r"|\d{4}[/\-\.]\d{1,2}[/\-\.]\d{1,2}"
    r"|\d{1,2}[\s\-]+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*[\s\-,]+\d{4})"
)


def extract_date_of_birth(text: str) -> str | None:
    t = normalize_indic_digits(text)
    labeled = re.search(
        rf"(?:DOB|D\.O\.B\.?|Date\s*of\s*Birth|जन्म\s*तिथि|जन्म\s*तारीख)\s*[:\-]?\s*({_DATE_TOKEN})",
        t,
        re.IGNORECASE,
    )
    if labeled:
        return labeled.group(1).strip()
    yob = re.search(r"(?:Year\s*of\s*Birth|YOB)\s*[:\-]?\s*((?:19|20)\d{2})", t, re.IGNORECASE)
    if yob:
        return yob.group(1)
    for pattern in (
        r"\b\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{4}\b",
        r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b",
    ):
        match = re.search(pattern, t)
        if match:
            return match.group(0)
    return None


def extract_issue_date(text: str) -> str | None:
    t = normalize_indic_digits(text)
    m = re.search(
        rf"(?:date\s*of\s*issue|issue\s*date|issued\s*(?:on|date)|DOI)\s*[:\-]?\s*({_DATE_TOKEN})",
        t,
        re.IGNORECASE,
    )
    return m.group(1).strip() if m else None


def extract_expiry_date(text: str) -> str | None:
    t = normalize_indic_digits(text)
    m = re.search(
        rf"(?:valid\s*till|valid\s*upto|expiry(?:\s*date)?|date\s*of\s*expiry|expires)\s*[:\-]?\s*({_DATE_TOKEN})",
        t,
        re.IGNORECASE,
    )
    return m.group(1).strip() if m else None


def extract_address(lines: list[str]) -> str | None:
    addr_labels = ("address", "पता", "ঠিকানা", "முகவரி", "చిరునామా", "ವಿಳಾಸ")
    for idx, line in enumerate(lines):
        clean = line.strip()
        lower = clean.lower()
        for label in addr_labels:
            if lower.startswith(label) or clean.startswith(label):
                candidate = re.sub(
                    rf"^{re.escape(label)}\s*[:\-]?\s*",
                    "",
                    clean,
                    flags=re.IGNORECASE,
                ).strip()
                parts = [candidate] if candidate else []
                for extra in lines[idx + 1 : idx + 3]:
                    ex = extra.strip()
                    if not ex or re.match(r"^(?:dob|male|female|aadhaar|pan|phone|email|help@)", ex, re.IGNORECASE):
                        break
                    parts.append(ex)
                if parts:
                    return ", ".join(p for p in parts if p)[:240]
    for line in lines:
        if re.search(r"\b[1-9][0-9]{5}\b", normalize_indic_digits(line)):
            return line.strip()[:240]
    return None


def infer_document_type_from_text(text: str) -> str | None:
    upper = text.upper()
    if "UNIQUE IDENTIFICATION AUTHORITY" in upper or "AADHAAR" in upper or "UIDAI" in upper or "आधार" in text:
        return "Aadhaar Card"
    if "INCOME TAX DEPARTMENT" in upper or "PERMANENT ACCOUNT NUMBER" in upper:
        return "PAN Card"
    if "ELECTION COMMISSION" in upper or "ELECTOR" in upper or "EPIC" in upper:
        return "Voter ID"
    if "DRIVING LICEN" in upper or "MOTOR VEHICLES" in upper:
        return "Driver’s License"
    if "PASSPORT" in upper or "P<IND" in upper:
        return "Passport"
    if "VISA" in upper:
        return "Visa"
    return None


def compute_field_confidence(
    field_value: str | None,
    lines_with_conf: list[dict[str, Any]],
    fallback_avg: float | None,
) -> dict[str, Any]:
    """Match an extracted field value back to OCR lines/tokens to assign real field-level confidence."""
    if not field_value:
        return {"confidence": None, "level": "UNAVAILABLE", "box": None, "source_line": None}

    needle = re.sub(r"[^A-Za-z0-9\u0900-\u0D7F]+", "", normalize_indic_digits(str(field_value))).lower()
    best_conf = None
    best_box = None
    best_line = None

    for item in lines_with_conf:
        if not isinstance(item, dict):
            continue
        raw_line = str(item.get("text", ""))
        hay = re.sub(r"[^A-Za-z0-9\u0900-\u0D7F]+", "", normalize_indic_digits(raw_line)).lower()
        if not hay:
            continue
        if needle and (needle in hay or (len(needle) >= 4 and needle[:4] in hay)):
            c = item.get("confidence")
            if c is not None:
                c = max(0.0, min(1.0, float(c)))
                if best_conf is None or c > best_conf:
                    best_conf = c
                    best_box = item.get("box")
                    best_line = raw_line

    if best_conf is None:
        best_conf = fallback_avg

    if best_conf is None:
        level = "UNAVAILABLE"
        field_status = "EXTRACTED_NO_CONFIDENCE"
    elif best_conf >= 0.85:
        level = "HIGH"
        field_status = "EXTRACTED"
    elif best_conf >= 0.65:
        level = "MEDIUM"
        field_status = "EXTRACTED"
    else:
        level = "LOW"
        field_status = "LOW_CONFIDENCE"

    return {
        "confidence": round(best_conf, 3) if best_conf is not None else None,
        "confidence_pct": round(best_conf * 100, 1) if best_conf is not None else None,
        "level": level,
        "status": field_status,
        "box": best_box,
        "source_line": best_line,
    }


def extract_fields_from_text(
    text: str,
    *,
    lines_with_conf: list[dict[str, Any]] | None = None,
    avg_confidence: float | None = None,
    document_type_hint: str | None = None,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, Any]]:
    """
    Extract structured fields, per-field confidence metadata, and format/checksum validation results.
    """
    normalized_text = normalize_spaces(text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    fields: dict[str, Any] = {}
    validations: dict[str, Any] = {}

    mrz = parse_passport_mrz(text)
    if mrz:
        validations["mrz"] = mrz
        if mrz.get("full_name"):
            fields["name"] = mrz["full_name"]
        if mrz.get("passport_number"):
            fields["document_number"] = mrz["passport_number"]
            fields["passport_number"] = mrz["passport_number"]
        if mrz.get("date_of_birth"):
            fields["date_of_birth"] = mrz["date_of_birth"]
        if mrz.get("expiry_date"):
            fields["expiry_date"] = mrz["expiry_date"]
        if mrz.get("nationality"):
            fields["nationality"] = mrz["nationality"]
        if mrz.get("gender"):
            fields["gender"] = mrz["gender"]

    primary_name, local_name = extract_names(lines)
    name = fields.get("name") or primary_name
    if name:
        fields["name"] = name
    if local_name:
        fields["local_script_name"] = local_name

    father = extract_father_name(lines)
    if father:
        fields["father_name"] = father

    gender = fields.get("gender") or extract_gender(normalized_text)
    if gender:
        fields["gender"] = gender

    dob = fields.get("date_of_birth") or extract_date_of_birth(normalized_text)
    if dob:
        fields["date_of_birth"] = dob

    issue_dt = fields.get("issue_date") or extract_issue_date(normalized_text)
    if issue_dt:
        fields["issue_date"] = issue_dt

    expiry = fields.get("expiry_date") or extract_expiry_date(normalized_text)
    if expiry:
        fields["expiry_date"] = expiry

    inferred_type = infer_document_type_from_text(text)
    hint = (document_type_hint or inferred_type or "").lower()

    aadhaar = extract_aadhaar_number(text)
    pan = extract_pan_number(text)
    passport_no = extract_passport_number(text)
    epic = extract_epic_number(text)
    dl = extract_dl_number(text)

    if aadhaar:
        fields["aadhaar_number"] = aadhaar
        validations["aadhaar_verhoeff"] = {
            "valid": verify_verhoeff(aadhaar),
            "rule": "UIDAI Verhoeff checksum (12 digits, starts 2-9)",
        }
        if "aadhaar" in hint or not fields.get("document_number"):
            fields["document_number"] = aadhaar

    if pan:
        fields["pan_number"] = pan
        validations["pan_format"] = validate_pan_format(pan)
        if "pan" in hint or not fields.get("document_number"):
            fields["document_number"] = pan

    if passport_no and not fields.get("passport_number"):
        fields["passport_number"] = passport_no
        validations["passport_format"] = {"valid": validate_indian_passport_format(passport_no)}
        if "passport" in hint or not fields.get("document_number"):
            fields["document_number"] = passport_no

    if epic:
        fields["voter_id_number"] = epic
        validations["epic_format"] = {"valid": validate_epic_format(epic)}
        if "voter" in hint or not fields.get("document_number"):
            fields["document_number"] = epic

    if dl:
        fields["dl_number"] = dl
        validations["dl_format"] = {"valid": validate_indian_dl_format(dl)}
        if "licen" in hint or "dl" in hint or not fields.get("document_number"):
            fields["document_number"] = dl

    address = extract_address(lines)
    if address:
        fields["address"] = address
        pin = extract_pin_code(address)
        if pin:
            fields["pin_code"] = pin

    if inferred_type:
        fields["detected_document_type"] = inferred_type

    conf_lines = lines_with_conf or []
    field_confidences = {
        key: compute_field_confidence(str(val), conf_lines, avg_confidence)
        for key, val in fields.items()
        if val is not None and key != "detected_document_type"
    }

    return fields, field_confidences, validations


def ocr_image(
    img_cv: np.ndarray,
    source_path: str | None = None,
    *,
    language: str = "eng",
    document_type_hint: str | None = None,
) -> dict[str, Any]:
    """
    Run OCR using the best available local engine:
      1. Digital PDF embedded text layer (when PDF has selectable text)
      2. PaddleOCR (lazy-loaded, Indian languages supported)
      3. Tesseract OCR (with configured language pack + fallback to eng)
    """
    lines_with_conf: list[dict[str, Any]] = []
    engine_errors: list[str] = []

    # 1. Digital PDF text layer shortcut (high precision, zero OCR error)
    if source_path and str(source_path).lower().endswith(".pdf"):
        pdf_text = extract_pdf_text_layer(source_path)
        if pdf_text and len(pdf_text) >= 25:
            pdf_lines = [{"text": ln.strip(), "confidence": 0.98, "box": None} for ln in pdf_text.splitlines() if ln.strip()]
            fields, field_conf, validations = extract_fields_from_text(
                pdf_text,
                lines_with_conf=pdf_lines,
                avg_confidence=0.98,
                document_type_hint=document_type_hint,
            )
            return {
                "text": pdf_text,
                "fields": fields,
                "field_confidences": field_conf,
                "validations": validations,
                "scripts_detected": detect_scripts(pdf_text),
                "avg_confidence": 0.98,
                "error": None,
                "engine": "pdf_text_layer",
                "language": language,
                "lines": pdf_lines,
            }

    # 2. PaddleOCR (lazy-loaded)
    if settings.paddle_ocr_enabled and source_path and is_paddle_available():
        paddle_result = run_paddle_ocr(source_path, lang=language)
        if paddle_result.get("success") and paddle_result.get("text"):
            text = paddle_result.get("text", "")
            p_lines = paddle_result.get("lines", [])
            avg_c = paddle_result.get("average_confidence")
            fields, field_conf, validations = extract_fields_from_text(
                text,
                lines_with_conf=p_lines,
                avg_confidence=avg_c,
                document_type_hint=document_type_hint,
            )
            return {
                "text": text,
                "fields": fields,
                "field_confidences": field_conf,
                "validations": validations,
                "scripts_detected": detect_scripts(text),
                "avg_confidence": avg_c,
                "error": None,
                "engine": "paddleocr",
                "language": language,
                "lines": p_lines,
            }
        if paddle_result.get("error"):
            engine_errors.append(f"PaddleOCR: {paddle_result['error']}")

    # 3. Tesseract fallback
    tess_bin = bool(shutil.which("tesseract") or (settings.tesseract_cmd and shutil.which(settings.tesseract_cmd)))
    if not (TESSERACT_IMPORTED and tess_bin and pytesseract is not None and Output is not None):
        engine_errors.append("Tesseract OCR binary or pytesseract is not installed on this host.")
        return {
            "text": "",
            "fields": {},
            "field_confidences": {},
            "validations": {},
            "scripts_detected": [],
            "avg_confidence": None,
            "error": " | ".join(engine_errors),
            "engine": "unavailable",
            "language": language,
            "lines": [],
        }

    try:
        pil_image = image_to_pil(img_cv)
        # Validate requested Tesseract language pack; fall back cleanly to eng if missing
        effective_lang = language or "eng"
        try:
            avail = set(pytesseract.get_languages(config=""))
            requested_parts = [p.strip() for p in effective_lang.split("+") if p.strip()]
            valid_parts = [p for p in requested_parts if p in avail]
            if valid_parts:
                effective_lang = "+".join(valid_parts)
            elif "eng" in avail:
                effective_lang = "eng"
        except Exception:
            pass

        data = pytesseract.image_to_data(pil_image, lang=effective_lang, output_type=Output.DICT)
        confidences = []
        line_buckets: dict[tuple[int, int, int], dict[str, Any]] = {}

        for i, (text_value, conf) in enumerate(zip(data.get("text", []), data.get("conf", []))):
            tv = (text_value or "").strip()
            if not tv:
                continue
            c_val = None
            try:
                raw_c = float(conf)
                if raw_c >= 0:
                    c_val = max(0.0, min(1.0, raw_c / 100.0))
                    confidences.append(c_val)
            except (ValueError, TypeError):
                pass

            key = (
                data.get("block_num", [0])[i],
                data.get("par_num", [0])[i],
                data.get("line_num", [0])[i],
            )
            bucket = line_buckets.setdefault(key, {"words": [], "confs": [], "boxes": []})
            bucket["words"].append(tv)
            if c_val is not None:
                bucket["confs"].append(c_val)
            try:
                x = int(data["left"][i])
                y = int(data["top"][i])
                w = int(data["width"][i])
                h = int(data["height"][i])
                bucket["boxes"].append((x, y, x + w, y + h))
            except Exception:
                pass

        text_lines = []
        for b in line_buckets.values():
            line_text = " ".join(b["words"])
            avg_line_c = float(np.mean(b["confs"])) if b["confs"] else None
            box = None
            if b["boxes"]:
                x1 = min(bx[0] for bx in b["boxes"])
                y1 = min(bx[1] for bx in b["boxes"])
                x2 = max(bx[2] for bx in b["boxes"])
                y2 = max(bx[3] for bx in b["boxes"])
                box = [x1, y1, x2, y2]
            lines_with_conf.append({"text": line_text, "confidence": avg_line_c, "box": box})
            text_lines.append(line_text)

        full_text = "\n".join(text_lines)
        avg_conf = float(np.mean(confidences)) if confidences else None
        fields, field_conf, validations = extract_fields_from_text(
            full_text,
            lines_with_conf=lines_with_conf,
            avg_confidence=avg_conf,
            document_type_hint=document_type_hint,
        )
        return {
            "text": full_text,
            "fields": fields,
            "field_confidences": field_conf,
            "validations": validations,
            "scripts_detected": detect_scripts(full_text),
            "avg_confidence": round(avg_conf, 4) if avg_conf is not None else None,
            "error": None,
            "engine": "tesseract",
            "language": effective_lang,
            "lines": lines_with_conf,
        }
    except Exception as exc:
        return {
            "text": "",
            "fields": {},
            "field_confidences": {},
            "validations": {},
            "scripts_detected": [],
            "avg_confidence": None,
            "error": str(exc),
            "engine": "unavailable",
            "language": language,
            "lines": [],
        }


def hybrid_ocr(
    img_cv: np.ndarray,
    source_path: str | None = None,
    *,
    language: str = "eng",
    document_type_hint: str | None = None,
) -> dict[str, Any]:
    local_result = ocr_image(
        img_cv,
        source_path=source_path,
        language=language,
        document_type_hint=document_type_hint,
    )

    if not settings.sarvam_configured or not source_path:
        return {
            **local_result,
            "engine": local_result.get("engine") or "unavailable",
            "sarvam_status": "not_configured" if not settings.sarvam_configured else "skipped",
            "sarvam_text": "",
            "sarvam_blocks": [],
            "sarvam_job_id": None,
        }

    sarvam_result = run_sarvam_digitise(source_path, language=language)
    if sarvam_result.get("success") and sarvam_result.get("text"):
        sarvam_text = sarvam_result.get("text", "")
        sarvam_fields, sarvam_field_conf, sarvam_validations = extract_fields_from_text(
            sarvam_text,
            lines_with_conf=local_result.get("lines", []),
            avg_confidence=local_result.get("avg_confidence"),
            document_type_hint=document_type_hint,
        )
        combined_fields = dict(local_result.get("fields", {}))
        combined_conf = dict(local_result.get("field_confidences", {}))
        combined_val = dict(local_result.get("validations", {}))
        for k, v in sarvam_fields.items():
            if v:
                combined_fields[k] = v
                if k in sarvam_field_conf:
                    combined_conf[k] = sarvam_field_conf[k]
        combined_val.update(sarvam_validations)

        return {
            "text": sarvam_text,
            "fields": combined_fields,
            "field_confidences": combined_conf,
            "validations": combined_val,
            "scripts_detected": detect_scripts(sarvam_text),
            "avg_confidence": local_result.get("avg_confidence"),
            "error": None,
            "engine": "hybrid_sarvam+" + (local_result.get("engine") or "none"),
            "language": language,
            "local_engine": local_result.get("engine"),
            "local_text": local_result.get("text", ""),
            "sarvam_status": "success",
            "sarvam_text": sarvam_text,
            "sarvam_blocks": sarvam_result.get("blocks", []),
            "sarvam_job_id": sarvam_result.get("job_id"),
            "lines": local_result.get("lines", []),
        }

    return {
        **local_result,
        "sarvam_status": "failed",
        "sarvam_error": sarvam_result.get("error"),
        "sarvam_text": "",
        "sarvam_blocks": [],
        "sarvam_job_id": sarvam_result.get("job_id"),
    }
