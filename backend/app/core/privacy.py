from __future__ import annotations

import re
from typing import Any


def mask_aadhaar(value: str | None) -> str | None:
    if not value:
        return value
    digits = re.sub(r"\D", "", str(value))
    if len(digits) == 12:
        return f"XXXX XXXX {digits[-4:]}"
    return mask_generic(value, keep_last=4)


def mask_pan(value: str | None) -> str | None:
    if not value:
        return value
    s = str(value).strip().upper()
    if len(s) == 10:
        return f"XXXXX{s[5:9]}X"
    return mask_generic(s, keep_last=4)


def mask_generic(value: str | None, keep_last: int = 4) -> str | None:
    if not value:
        return value
    s = str(value).strip()
    if len(s) <= keep_last:
        return "*" * len(s)
    return "X" * (len(s) - keep_last) + s[-keep_last:]


def mask_dob(value: str | None) -> str | None:
    if not value:
        return value
    s = str(value).strip()
    match = re.search(r"(\d{4})", s)
    if match:
        return f"XX/XX/{match.group(1)}"
    return "XX/XX/XXXX"


def mask_address(value: str | None) -> str | None:
    if not value:
        return value
    s = str(value).strip()
    if len(s) <= 12:
        return "*** (masked)"
    # Keep trailing region/PIN hint only
    return f"***, {s[-10:]}"


def mask_document_number(value: str | None, doc_type: str | None = None) -> str | None:
    if not value:
        return value
    dt = (doc_type or "").lower()
    if "aadhaar" in dt or "aadhar" in dt:
        return mask_aadhaar(value)
    if "pan" in dt:
        return mask_pan(value)
    return mask_generic(value, keep_last=4)


def mask_fields_dict(
    fields: dict[str, Any] | None,
    *,
    doc_type: str | None = None,
    mask_name: bool = False,
) -> dict[str, Any]:
    if not fields:
        return {}
    out: dict[str, Any] = {}
    for k, v in fields.items():
        if v is None:
            out[k] = None
            continue
        kl = k.lower()
        if "aadhaar" in kl or "aadhar" in kl:
            out[k] = mask_aadhaar(str(v))
        elif "pan_number" in kl or kl == "pan":
            out[k] = mask_pan(str(v))
        elif kl in {"document_number", "passport_number", "visa_number", "voter_id_number", "dl_number", "id_number"}:
            out[k] = mask_document_number(str(v), doc_type)
        elif "dob" in kl or "date_of_birth" in kl:
            out[k] = mask_dob(str(v))
        elif "address" in kl:
            out[k] = mask_address(str(v))
        elif mask_name and "name" in kl:
            parts = str(v).split()
            out[k] = " ".join(p[0] + "***" if len(p) > 1 else p for p in parts)
        else:
            out[k] = v
    return out


def sanitize_filename(filename: str | None) -> str:
    if not filename:
        return "document"
    name = re.sub(r"[^A-Za-z0-9._\- ]+", "_", str(filename).strip())
    return name[:180] or "document"
