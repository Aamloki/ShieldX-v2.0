from __future__ import annotations

import io
import os
from typing import Any

import numpy as np
from PIL import Image, ImageChops

try:
    import cv2  # type: ignore

    CV2_AVAILABLE = True
except Exception:
    cv2 = None
    CV2_AVAILABLE = False


def _to_gray(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return img.astype(np.float32)
    b, g, r = img[:, :, 0], img[:, :, 1], img[:, :, 2]
    return (0.114 * b + 0.587 * g + 0.299 * r).astype(np.float32)


def image_entropy(gray: np.ndarray) -> float:
    hist, _ = np.histogram(gray.flatten(), bins=256, range=(0, 256))
    total = max(float(hist.sum()), 1.0)
    probs = hist / total
    probs = probs[probs > 0]
    return float(-np.sum(probs * np.log2(probs)))


def check_blur(gray: np.ndarray) -> float:
    if CV2_AVAILABLE and cv2 is not None:
        return float(cv2.Laplacian(gray.astype(np.uint8), cv2.CV_64F).var())
    g = gray.astype(np.float64)
    if g.shape[0] < 3 or g.shape[1] < 3:
        return 0.0
    lap = g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4.0 * g[1:-1, 1:-1]
    return float(lap.var())


def error_level_analysis(source_path: str, quality: int = 90) -> dict[str, Any]:
    """Basic JPEG Error Level Analysis (ELA) heuristic. Non-conclusive indicator only."""
    try:
        with Image.open(source_path) as orig:
            rgb = orig.convert("RGB")
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=quality)
            buf.seek(0)
            recomp = Image.open(buf).convert("RGB")
            diff = np.asarray(ImageChops.difference(rgb, recomp), dtype=np.float32)
            mean_err = float(np.mean(diff))
            std_err = float(np.std(diff))
            max_err = float(np.max(diff))
            # Localized high variance relative to mean can hint at spliced regions
            ratio = (std_err / mean_err) if mean_err > 0.5 else 0.0
            flagged = ratio > 2.3 and max_err > 55
            score = max(0.0, min(1.0, (ratio - 1.2) / 2.2)) if mean_err > 0.5 else 0.0
            return {
                "performed": True,
                "flagged": bool(flagged),
                "score": round(score, 3),
                "mean_error": round(mean_err, 2),
                "std_error": round(std_err, 2),
                "ratio": round(ratio, 2),
            }
    except Exception:
        return {"performed": False, "flagged": False, "score": 0.0}


def has_suspicious_metadata(path: str) -> tuple[bool, list[str]]:
    editor_markers = (
        "photoshop",
        "adobe",
        "gimp",
        "canva",
        "corel",
        "paint.net",
        "lightroom",
        "affinity",
        "illustrator",
        "snapseed",
        "picsart",
        "pixelmator",
    )
    hits: list[str] = []
    try:
        if path.lower().endswith(".pdf"):
            with open(path, "rb") as f:
                raw = f.read(65536).decode("latin-1", errors="ignore").lower()
            for marker in editor_markers:
                if marker in raw:
                    hits.append(marker)
            return bool(hits), hits

        with Image.open(path) as im:
            info = im.info or {}
            exif_raw = ""
            try:
                exif = im.getexif()
                exif_raw = " ".join(str(v) for v in exif.values()) if exif else ""
            except Exception:
                pass
            combined = (str(info) + " " + exif_raw).lower()
            for marker in editor_markers:
                if marker in combined:
                    hits.append(marker)
    except Exception:
        return False, []
    return bool(hits), hits


def simple_duplicated_region_score(gray: np.ndarray) -> float:
    h, w = gray.shape[:2]
    if h < 120 or w < 120:
        return 0.0
    small = gray[::4, ::4]
    sh, sw = small.shape
    bh, bw = 24, 24
    blocks = [
        small[y : y + bh, x : x + bw]
        for y in range(0, sh - bh + 1, bh)
        for x in range(0, sw - bw + 1, bw)
    ][:64]
    if len(blocks) < 4:
        return 0.0

    # Filter out flat background blocks (white paper always repeats!)
    textured = [b.flatten().astype(np.float32) for b in blocks if float(np.std(b)) > 18.0]
    if len(textured) < 3:
        return 0.0

    matches = comparisons = 0
    for i in range(len(textured) - 1):
        a = textured[i]
        a_n = a - a.mean()
        a_norm = float(np.linalg.norm(a_n))
        if a_norm == 0:
            continue
        for j in range(i + 1, len(textured)):
            b = textured[j]
            b_n = b - b.mean()
            b_norm = float(np.linalg.norm(b_n))
            if b_norm == 0:
                continue
            comparisons += 1
            corr = float(np.dot(a_n, b_n) / (a_norm * b_norm))
            if corr > 0.94:
                matches += 1
    return float(matches / max(1, comparisons))


def analyze_document(img_cv: np.ndarray, source_path: str | None = None) -> dict[str, Any]:
    """
    Perform heuristic image forensics. Results are advisory indicators ONLY
    and never conclusive proof of tampering.
    """
    indicators: list[dict[str, Any]] = []
    gray = _to_gray(img_cv)
    blur = check_blur(gray)
    entropy = image_entropy(gray)

    if blur < 85:
        indicators.append(
            {
                "type": "low_sharpness",
                "severity": "medium" if blur < 45 else "low",
                "score": round(min(1.0, 1.0 - blur / 85.0), 3),
                "confidence": 0.72,
                "explanation": f"Low sharpness detected (Laplacian variance {blur:.1f}). May indicate motion blur, low resolution, or heavy re-saving.",
                "evidence_ref": "image_quality:sharpness",
            }
        )

    if entropy < 4.0:
        indicators.append(
            {
                "type": "low_entropy",
                "severity": "low",
                "score": round(min(1.0, 1.0 - entropy / 4.0), 3),
                "confidence": 0.55,
                "explanation": f"Low image entropy ({entropy:.2f}) may indicate aggressive compression, smoothing, or synthetic flat background.",
                "evidence_ref": "image_forensics:entropy",
            }
        )

    meta_flag = False
    if source_path and os.path.exists(source_path):
        meta_flag, hits = has_suspicious_metadata(source_path)
        if meta_flag:
            indicators.append(
                {
                    "type": "editing_software_metadata",
                    "severity": "high",
                    "score": 0.72,
                    "confidence": 0.8,
                    "explanation": f"File metadata references image/PDF editing software ({', '.join(hits[:4])}). Verify original issuance.",
                    "evidence_ref": "file_metadata:software_tag",
                }
            )

    ela = {"performed": False, "flagged": False, "score": 0.0}
    if source_path and os.path.exists(source_path) and source_path.lower().endswith((".jpg", ".jpeg")):
        ela = error_level_analysis(source_path)
        if ela.get("flagged"):
            indicators.append(
                {
                    "type": "ela_inconsistency",
                    "severity": "medium",
                    "score": float(ela["score"]),
                    "confidence": 0.52,
                    "explanation": (
                        f"JPEG Error Level Analysis detected uneven compression variance "
                        f"(std/mean ratio {ela.get('ratio')}). Heuristic only — inspect text and photo borders."
                    ),
                    "evidence_ref": "image_forensics:ela",
                }
            )

    dup = simple_duplicated_region_score(gray)
    if dup > 0.18:
        indicators.append(
            {
                "type": "duplicated_regions",
                "severity": "medium" if dup < 0.35 else "high",
                "score": round(min(1.0, dup), 3),
                "confidence": 0.58,
                "explanation": f"Repeated textured regions detected (correlation ratio {dup:.2f}). May indicate copy-move editing or repeating watermark patterns.",
                "evidence_ref": "image_forensics:block_correlation",
            }
        )

    b = min(1.0, max(0.0, 1.0 - blur / 260.0))
    e = min(1.0, max(0.0, 1.0 - entropy / 7.8))
    ela_s = float(ela.get("score", 0.0))
    anomaly = max(
        0.0,
        min(
            1.0,
            0.28 * b
            + 0.12 * e
            + 0.25 * dup
            + 0.15 * ela_s
            + 0.20 * (0.75 if meta_flag else 0.0),
        ),
    )

    return {
        "anomaly_score": round(float(anomaly), 4),
        "indicators": indicators,
        "metrics": {
            "laplacian_sharpness": round(blur, 2),
            "entropy": round(entropy, 2),
            "duplicated_region_ratio": round(dup, 4),
            "ela": ela,
            "metadata_editor_flagged": meta_flag,
        },
        "method": "heuristic_image_forensics_v2",
        "disclaimer": "Heuristic indicators highlight areas for human review and are not forensic proof of tampering.",
    }
