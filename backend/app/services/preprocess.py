from __future__ import annotations

import io
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps

try:
    import cv2  # type: ignore

    CV2_AVAILABLE = True
except Exception:
    cv2 = None
    CV2_AVAILABLE = False


class PdfProcessingError(RuntimeError):
    """Raised when a PDF cannot be rendered with available backends."""


def get_pdf_backend_status() -> dict[str, Any]:
    backends = []
    try:
        import pypdfium2  # noqa: F401
        backends.append("pypdfium2")
    except Exception:
        pass
    try:
        import fitz  # noqa: F401
        backends.append("pymupdf")
    except Exception:
        pass
    try:
        import pdf2image  # noqa: F401
        import shutil
        if shutil.which("pdftoppm"):
            backends.append("pdf2image+poppler")
    except Exception:
        pass
    return {
        "available": len(backends) > 0,
        "backends": backends,
    }


def pdf_to_images(path: str, *, max_pages: int = 5, dpi: int = 200) -> list[str]:
    """
    Render PDF pages to PNG files using whichever backend is installed:
      1. pypdfium2 (pure wheel, no Poppler required)
      2. PyMuPDF (fitz)
      3. pdf2image + Poppler
    """
    pdf_path = Path(path)
    if not pdf_path.exists():
        raise PdfProcessingError(f"PDF file not found: {path}")

    out_paths: list[str] = []
    errors: list[str] = []

    # 1. pypdfium2
    try:
        import pypdfium2 as pdfium  # type: ignore

        pdf = pdfium.PdfDocument(str(pdf_path))
        total = min(len(pdf), max_pages)
        scale = dpi / 72.0
        for i in range(total):
            page = pdf[i]
            bitmap = page.render(scale=scale)
            pil_img = bitmap.to_pil().convert("RGB")
            out = str(pdf_path.with_name(f"{pdf_path.stem}_page{i + 1}.png"))
            pil_img.save(out, format="PNG")
            out_paths.append(out)
        if out_paths:
            return out_paths
    except Exception as exc:
        errors.append(f"pypdfium2: {exc}")

    # 2. PyMuPDF (fitz)
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        total = min(len(doc), max_pages)
        zoom = dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)
        for i in range(total):
            pix = doc.load_page(i).get_pixmap(matrix=mat, alpha=False)
            out = str(pdf_path.with_name(f"{pdf_path.stem}_page{i + 1}.png"))
            pix.save(out)
            out_paths.append(out)
        doc.close()
        if out_paths:
            return out_paths
    except Exception as exc:
        errors.append(f"pymupdf: {exc}")

    # 3. pdf2image + Poppler
    try:
        from pdf2image import convert_from_path  # type: ignore

        images = convert_from_path(str(pdf_path), first_page=1, last_page=max_pages, dpi=dpi)
        for i, im in enumerate(images):
            out = str(pdf_path.with_name(f"{pdf_path.stem}_page{i + 1}.png"))
            im.convert("RGB").save(out, format="PNG")
            out_paths.append(out)
        if out_paths:
            return out_paths
    except Exception as exc:
        errors.append(f"pdf2image: {exc}")

    raise PdfProcessingError(
        "Unable to render PDF. Install pypdfium2, PyMuPDF, or Poppler + pdf2image. "
        f"Details: {'; '.join(errors)}"
    )


def pdf_to_image(path: str, dpi: int = 200) -> str:
    """Render first page of a PDF to PNG (canonical helper used by routes)."""
    pages = pdf_to_images(path, max_pages=1, dpi=dpi)
    if not pages:
        raise PdfProcessingError("PDF contained no renderable pages.")
    return pages[0]


# Backward-compatible alias for legacy callers
def pdf_first_page(path: str) -> str:
    return pdf_to_image(path)


def extract_pdf_text_layer(path: str) -> str:
    """Extract embedded text layer from digital PDFs when available."""
    try:
        import pypdfium2 as pdfium  # type: ignore

        pdf = pdfium.PdfDocument(str(path))
        texts = []
        for i in range(min(len(pdf), 5)):
            tp = pdf[i].get_textpage()
            t = tp.get_text_range()
            if t:
                texts.append(t.strip())
        return "\n".join(texts).strip()
    except Exception:
        pass
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(path))
        texts = [doc.load_page(i).get_text("text").strip() for i in range(min(len(doc), 5))]
        doc.close()
        return "\n".join(t for t in texts if t).strip()
    except Exception:
        return ""


def get_pdf_page_count(path: str) -> int:
    try:
        import pypdfium2 as pdfium  # type: ignore
        return len(pdfium.PdfDocument(str(path)))
    except Exception:
        pass
    try:
        import fitz  # type: ignore
        doc = fitz.open(str(path))
        count = len(doc)
        doc.close()
        return count
    except Exception:
        return 1


def load_image_from_path(path: str) -> np.ndarray:
    """Load an image with EXIF auto-orientation as a BGR numpy array."""
    try:
        with Image.open(path) as pil_raw:
            pil_fixed = ImageOps.exif_transpose(pil_raw).convert("RGB")
            rgb = np.array(pil_fixed)
            return rgb[:, :, ::-1].copy()
    except Exception:
        if CV2_AVAILABLE and cv2 is not None:
            img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                return img
        raise ValueError(f"Could not decode image from path: {path}")


def image_to_png_bytes(img_bgr: np.ndarray, max_width: int = 1200) -> bytes:
    """Convert BGR numpy array to PNG bytes for secure encrypted preview storage."""
    rgb = img_bgr[:, :, ::-1]
    pil_img = Image.fromarray(rgb.astype(np.uint8))
    if pil_img.width > max_width:
        ratio = max_width / float(pil_img.width)
        new_h = max(1, int(pil_img.height * ratio))
        resample = getattr(Image, "Resampling", Image).LANCZOS
        pil_img = pil_img.resize((max_width, new_h), resample)
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def resize_keep_aspect(img: np.ndarray, max_width: int = 1600) -> np.ndarray:
    h, w = img.shape[:2]
    if w <= max_width:
        return img
    scale = max_width / float(w)
    new_w, new_h = int(w * scale), int(h * scale)
    if CV2_AVAILABLE and cv2 is not None:
        return cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
    pil = Image.fromarray(img[:, :, ::-1]).resize((new_w, new_h), getattr(Image, "Resampling", Image).LANCZOS)
    return np.array(pil)[:, :, ::-1].copy()


def _gray_np(img_bgr: np.ndarray) -> np.ndarray:
    if img_bgr.ndim == 2:
        return img_bgr
    # ITU-R BT.601 luma
    b, g, r = img_bgr[:, :, 0], img_bgr[:, :, 1], img_bgr[:, :, 2]
    return (0.114 * b + 0.587 * g + 0.299 * r).astype(np.float32)


def _laplacian_variance(gray: np.ndarray) -> float:
    if CV2_AVAILABLE and cv2 is not None:
        return float(cv2.Laplacian(gray.astype(np.uint8), cv2.CV_64F).var())
    # Pure numpy 3x3 Laplacian
    g = gray.astype(np.float64)
    if g.shape[0] < 3 or g.shape[1] < 3:
        return 0.0
    lap = (
        g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4.0 * g[1:-1, 1:-1]
    )
    return float(lap.var())


def estimate_skew_angle(img_bgr: np.ndarray) -> float:
    if not (CV2_AVAILABLE and cv2 is not None):
        return 0.0
    try:
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
        coords = np.column_stack(np.where(thresh > 0))
        if len(coords) < 200:
            return 0.0
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        elif angle > 45:
            angle = 90 - angle
        else:
            angle = -angle
        if abs(angle) > 15:
            return 0.0
        return round(float(angle), 2)
    except Exception:
        return 0.0


def deskew_image(img_bgr: np.ndarray, angle: float) -> np.ndarray:
    if not (CV2_AVAILABLE and cv2 is not None) or abs(angle) < 0.8 or abs(angle) > 15:
        return img_bgr
    h, w = img_bgr.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(img_bgr, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def enhance_contrast(img: np.ndarray) -> np.ndarray:
    if not (CV2_AVAILABLE and cv2 is not None):
        return img
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return cv2.cvtColor(cv2.merge((clahe.apply(l), a, b)), cv2.COLOR_LAB2BGR)


def denoise(img: np.ndarray) -> np.ndarray:
    if not (CV2_AVAILABLE and cv2 is not None):
        return img
    return cv2.fastNlMeansDenoisingColored(img, None, 5, 5, 7, 21)


def order_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def detect_document_corners_and_warp(img: np.ndarray) -> dict[str, Any]:
    if not (CV2_AVAILABLE and cv2 is not None):
        return {"image": img, "warped": None, "found": False}
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edged = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 75, 200)
    contours, _ = cv2.findContours(edged, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    img_area = img.shape[0] * img.shape[1]
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:8]:
        area = cv2.contourArea(c)
        # Only warp if detected quad is a meaningful portion of the frame (avoid cropping text boxes!)
        if area < 0.25 * img_area or area > 0.98 * img_area:
            continue
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        if len(approx) == 4:
            rect = order_points(approx.reshape(4, 2))
            tl, tr, br, bl = rect
            max_w = max(int(np.linalg.norm(br - bl)), int(np.linalg.norm(tr - tl)))
            max_h = max(int(np.linalg.norm(tr - br)), int(np.linalg.norm(tl - bl)))
            if max_w < 200 or max_h < 150:
                continue
            dst = np.array([[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]], dtype="float32")
            matrix = cv2.getPerspectiveTransform(rect, dst)
            warp = cv2.warpPerspective(img, matrix, (max_w, max_h))
            return {"image": img, "warped": warp, "found": True}
    return {"image": img, "warped": None, "found": False}


def assess_document_quality(img_bgr: np.ndarray, *, skew_angle: float = 0.0) -> dict[str, Any]:
    """
    Evaluate image sharpness, brightness, contrast, glare, resolution, and skew.
    Returns an honest quality grade & actionable retake guidance.
    """
    h, w = img_bgr.shape[:2]
    gray = _gray_np(img_bgr)

    sharpness = _laplacian_variance(gray)
    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))
    glare_ratio = float(np.mean(gray >= 250))
    dark_ratio = float(np.mean(gray <= 15))
    min_dim = min(h, w)

    issues: list[str] = []
    # Component scores 0..1
    sharpness_score = max(0.0, min(1.0, sharpness / 180.0))
    if sharpness < 50:
        issues.append("Severely blurry image — text may be unreadable.")
    elif sharpness < 100:
        issues.append("Moderate blur detected — OCR confidence may be reduced.")

    # Ideal mean brightness 85..215
    if 85 <= brightness <= 215:
        brightness_score = 1.0
    elif brightness < 85:
        brightness_score = max(0.0, brightness / 85.0)
        if brightness < 55:
            issues.append("Image is severely underexposed / too dark.")
        else:
            issues.append("Image is slightly dark.")
    else:
        brightness_score = max(0.0, 1.0 - (brightness - 215) / 40.0)
        issues.append("Image is overexposed / washed out.")

    contrast_score = max(0.0, min(1.0, contrast / 55.0))
    if contrast < 25:
        issues.append("Low contrast between text and background.")

    resolution_score = max(0.0, min(1.0, min_dim / 600.0))
    if min_dim < 300:
        issues.append(f"Low resolution ({w}x{h}px) — upload a clearer scan (>= 600px min edge).")

    glare_score = max(0.0, min(1.0, 1.0 - (glare_ratio / 0.25)))
    if glare_ratio > 0.18:
        issues.append(f"Noticeable glare/over-saturation ({glare_ratio * 100:.1f}% saturated pixels).")

    skew_score = max(0.0, min(1.0, 1.0 - abs(skew_angle) / 15.0))
    if abs(skew_angle) > 5.0:
        issues.append(f"Document is tilted ({skew_angle:.1f}°).")

    composite = (
        0.32 * sharpness_score
        + 0.18 * brightness_score
        + 0.16 * contrast_score
        + 0.16 * resolution_score
        + 0.12 * glare_score
        + 0.06 * skew_score
    )
    composite_pct = round(composite * 100, 1)

    if composite >= 0.78 and not any("Severely" in x or "Low resolution" in x for x in issues):
        grade = "GOOD"
    elif composite >= 0.55:
        grade = "ACCEPTABLE"
    elif composite >= 0.35:
        grade = "POOR"
    else:
        grade = "UNUSABLE"

    return {
        "score": round(composite, 3),
        "score_pct": composite_pct,
        "grade": grade,
        "resolution": {"width": w, "height": h},
        "metrics": {
            "sharpness_laplacian": round(sharpness, 2),
            "brightness_mean": round(brightness, 2),
            "contrast_std": round(contrast, 2),
            "glare_ratio": round(glare_ratio, 4),
            "dark_ratio": round(dark_ratio, 4),
            "skew_angle_deg": round(skew_angle, 2),
        },
        "issues": issues,
        "retake_recommended": grade in {"POOR", "UNUSABLE"},
        "engine": "opencv" if CV2_AVAILABLE else "numpy_fallback",
    }


def preprocess_document(path: str) -> dict[str, Any]:
    raw_img = load_image_from_path(path)
    resized = resize_keep_aspect(raw_img)
    skew = estimate_skew_angle(resized)
    quality = assess_document_quality(resized, skew_angle=skew)

    deskewed = deskew_image(resized, skew)
    processed = enhance_contrast(denoise(deskewed))
    warp = detect_document_corners_and_warp(processed)
    final = warp["warped"] if warp["warped"] is not None else processed

    return {
        "image": final,
        "original_image": resized,
        "quality": quality,
        "debug": {
            "warp_found": warp["found"],
            "skew_angle_deg": skew,
            "opencv_available": CV2_AVAILABLE,
            "dimensions": [int(final.shape[1]), int(final.shape[0])],
        },
    }
