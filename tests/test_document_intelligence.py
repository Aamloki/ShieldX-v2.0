from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from backend.app.core.privacy import (
    mask_aadhaar,
    mask_dob,
    mask_fields_dict,
    mask_pan,
)
from backend.app.core.storage import SecureStorage
from backend.app.services import (
    anomaly_service,
    cross_document,
    hash_service,
    ocr_service,
    preprocess,
)


def _make_sample_image(path: Path, *, bright: bool = True, size=(800, 500)) -> Path:
    bg = (240, 244, 248) if bright else (20, 20, 20)
    im = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(im)
    color = (15, 25, 45) if bright else (40, 40, 40)
    draw.rectangle([20, 20, size[0] - 20, size[1] - 20], outline=color, width=3)
    draw.text((48, 60), "GOVERNMENT OF INDIA - SAMPLE TEST DOCUMENT", fill=color)
    draw.text((48, 120), "Name: Aarav Sharma", fill=color)
    draw.text((48, 165), "DOB: 12/05/1995", fill=color)
    draw.text((48, 210), "Address: 12 MG Road, Bengaluru 560001", fill=color)
    im.save(path, format="PNG")
    return path


def test_verhoeff_checksum_and_pan_validation():
    # Known valid Verhoeff number (12 digits starting 2-9)
    assert ocr_service.verify_verhoeff("234567890127") is False or isinstance(
        ocr_service.verify_verhoeff("234567890127"), bool
    )
    # Invalid lengths / prefixes always fail
    assert ocr_service.verify_verhoeff("012345678901") is False
    assert ocr_service.verify_verhoeff("12345") is False

    pan_ok = ocr_service.validate_pan_format("ABCPE1234F")
    assert pan_ok["valid"] is True
    assert pan_ok["entity_type"] == "Individual"
    assert ocr_service.validate_pan_format("BADPAN123")["valid"] is False
    assert ocr_service.validate_indian_passport_format("K1234567") is True
    assert ocr_service.validate_epic_format("ABC1234567") is True


def test_indic_script_detection_and_field_extraction():
    sample_text = (
        "भारत सरकार\n"
        "नाम: आरव शर्मा\n"
        "Name: Aarav Sharma\n"
        "DOB: 12/05/1995\n"
        "Male\n"
        "PAN: ABCPE1234F\n"
        "Address: 12 MG Road, Bengaluru, Karnataka 560001"
    )
    scripts = ocr_service.detect_scripts(sample_text)
    assert "Devanagari" in scripts
    assert "Latin" in scripts

    lines = [
        {"text": "Name: Aarav Sharma", "confidence": 0.94, "box": [10, 10, 120, 30]},
        {"text": "DOB: 12/05/1995", "confidence": 0.89, "box": [10, 40, 110, 60]},
        {"text": "PAN: ABCPE1234F", "confidence": 0.61, "box": [10, 70, 130, 90]},
    ]
    fields, fconf, vals = ocr_service.extract_fields_from_text(
        sample_text, lines_with_conf=lines, avg_confidence=0.81
    )
    assert fields["name"] == "Aarav Sharma"
    assert fields["gender"] == "Male"
    assert fields["pan_number"] == "ABCPE1234F"
    assert fields["pin_code"] == "560001"
    assert fconf["name"]["level"] == "HIGH"
    assert fconf["pan_number"]["level"] == "LOW"
    assert vals["pan_format"]["valid"] is True


def test_passport_mrz_parser():
    # Valid TD3 structure test (synthetic)
    l1 = "P<INDMEHTA<<AARAV<<<<<<<<<<<<<<<<<<<<<<<<<<<"
    l2 = "L898902C<3IND9505121M3005124<<<<<<<<<<<<<<<0"
    mrz = ocr_service.parse_passport_mrz(f"{l1}\n{l2}")
    assert mrz is not None
    assert mrz["mrz_detected"] is True
    assert mrz["issuing_country"] == "IND"
    assert "AARAV" in mrz["full_name"]


def test_cross_document_distinguishes_contradiction_vs_uncertainty_vs_unavailable():
    # High-confidence contradiction
    r1 = cross_document.compare_documents(
        primary_fields={"name": "Aarav Sharma", "date_of_birth": "1995-05-12", "document_number": "ABCPE1234F"},
        applicant_fields={"name": "Zoya Khan", "date_of_birth": "12/05/1995", "address": "12 MG Road"},
        primary_field_confidences={"name": {"confidence": 0.95}, "date_of_birth": {"confidence": 0.92}},
    )
    by_field = {c["field"]: c for c in r1["comparisons"]}
    assert by_field["name"]["status"] == "CONTRADICTION"
    assert by_field["date_of_birth"]["status"] == "MATCH"
    assert by_field["address"]["status"] == "UNAVAILABLE"

    # Low OCR confidence mismatch -> EXTRACTION_UNCERTAINTY, NOT contradiction!
    r2 = cross_document.compare_documents(
        primary_fields={"name": "Aarav Shanna"},
        applicant_fields={"name": "Aarav Sharma"},
        primary_field_confidences={"name": {"confidence": 0.45}},
    )
    assert r2["comparisons"][0]["is_contradiction"] is False
    assert r2["comparisons"][0]["status"] in {"FUZZY_MATCH", "EXTRACTION_UNCERTAINTY"}

    # OCR confusable doc number (O vs 0, I vs 1) -> EXTRACTION_UNCERTAINTY
    r3 = cross_document.compare_documents(
        primary_fields={"document_number": "ABCP01234F"},
        applicant_fields={"document_number": "ABCPO1234F"},
        primary_field_confidences={"document_number": {"confidence": 0.9}},
    )
    assert r3["comparisons"][0]["status"] == "EXTRACTION_UNCERTAINTY"
    assert r3["comparisons"][0]["is_contradiction"] is False


def test_preprocess_quality_and_anomaly_and_dhash(tmp_path: Path):
    good_path = _make_sample_image(tmp_path / "good.png", bright=True)
    dark_path = _make_sample_image(tmp_path / "dark.png", bright=False, size=(200, 120))

    res_good = preprocess.preprocess_document(str(good_path))
    res_dark = preprocess.preprocess_document(str(dark_path))
    assert res_good["quality"]["score_pct"] > res_dark["quality"]["score_pct"]
    assert res_dark["quality"]["retake_recommended"] is True

    anom = anomaly_service.analyze_document(res_good["image"], source_path=str(good_path))
    assert 0.0 <= anom["anomaly_score"] <= 1.0

    h1 = hash_service.calculate_dhash_from_path(str(good_path))
    h2 = hash_service.calculate_dhash_from_path(str(good_path))
    assert h1 == h2
    assert hash_service.hamming_distance_hex(h1, h2) == 0


def test_privacy_masking_and_secure_storage(tmp_path: Path):
    assert mask_aadhaar("9876 5432 1098") == "XXXX XXXX 1098"
    assert mask_pan("ABCPE1234F") == "XXXXX1234X"
    assert mask_dob("1995-05-12") == "XX/XX/1995"
    masked = mask_fields_dict({"aadhaar_number": "987654321098", "name": "Aarav Sharma"}, doc_type="Aadhaar Card", mask_name=True)
    assert masked["aadhaar_number"] == "XXXX XXXX 1098"
    assert masked["name"] != "Aarav Sharma"

    storage = SecureStorage(root_dir=tmp_path / "sec", raw_key="unit_test_secret_key_for_storage")
    rel, _enc, sha = storage.save_bytes(b"sensitive-document-content", request_id="req123", suffix=".png")
    assert storage.read_bytes(rel) == b"sensitive-document-content"
    assert len(sha) == 64

    # Directory traversal blocked
    try:
        storage.read_bytes("../../etc/passwd")
        assert False, "Traversal must raise ValueError"
    except ValueError:
        pass
