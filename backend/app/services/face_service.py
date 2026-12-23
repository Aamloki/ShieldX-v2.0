from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image

from ..core.config import settings

try:
    import cv2  # type: ignore

    CV2_AVAILABLE = True
except Exception:
    cv2 = None
    CV2_AVAILABLE = False

try:
    from skimage.metrics import structural_similarity as ssim  # type: ignore

    SKIMAGE_AVAILABLE = True
except Exception:
    ssim = None
    SKIMAGE_AVAILABLE = False

_face_cascade = None


def _get_haar_cascade():
    global _face_cascade
    if _face_cascade is not None:
        return _face_cascade
    if CV2_AVAILABLE and cv2 is not None:
        try:
            path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            clf = cv2.CascadeClassifier(path)
            if not clf.empty():
                _face_cascade = clf
        except Exception:
            _face_cascade = None
    return _face_cascade


def get_face_provider_capabilities() -> dict[str, Any]:
    insightface_ok = False
    deepface_ok = False
    try:
        import insightface  # noqa: F401
        insightface_ok = True
    except Exception:
        pass
    try:
        import deepface  # noqa: F401
        deepface_ok = True
    except Exception:
        pass
    return {
        "configured_provider": settings.face_provider,
        "insightface_installed": insightface_ok,
        "deepface_installed": deepface_ok,
        "opencv_haar_available": _get_haar_cascade() is not None,
        "certified_pad_liveness": False,
        "match_threshold": settings.face_match_threshold,
        "review_threshold": settings.face_review_threshold,
        "honest_status": (
            "validated_embedding_model"
            if (insightface_ok or deepface_ok)
            else "basic_heuristic_prototype_only"
        ),
    }


def _load_bgr(path: str) -> np.ndarray | None:
    try:
        with Image.open(path) as im:
            rgb = np.asarray(im.convert("RGB"))
            return rgb[:, :, ::-1].copy()
    except Exception:
        return None


def _detect_faces_bgr(img_bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
    clf = _get_haar_cascade()
    if clf is None or cv2 is None:
        return []
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    faces = clf.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(48, 48))
    if len(faces) == 0:
        return []
    return sorted([(int(x), int(y), int(w), int(h)) for (x, y, w, h) in faces], key=lambda r: r[2] * r[3], reverse=True)


def assess_passive_liveness_heuristic(selfie_bgr: np.ndarray) -> dict[str, Any]:
    """
    Lightweight passive liveness indicator checks (blur, specular glare, color variance).
    IMPORTANT: This is NOT ISO/IEC 30107-3 certified Presentation Attack Detection (PAD).
    """
    h, w = selfie_bgr.shape[:2]
    b, g, r = selfie_bgr[:, :, 0].astype(np.float32), selfie_bgr[:, :, 1].astype(np.float32), selfie_bgr[:, :, 2].astype(np.float32)
    gray = 0.114 * b + 0.587 * g + 0.299 * r

    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return {"performed": False, "status": "QUALITY_TOO_LOW", "score": None, "certified_pad": False, "signals": []}

    lap = gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2] + gray[1:-1, 2:] - 4.0 * gray[1:-1, 1:-1]
    sharpness = float(lap.var())
    glare = float(np.mean(gray >= 252))
    color_std = float((np.std(r - g) + np.std(g - b)) / 2.0)

    signals = []
    risk_flags = 0

    if sharpness < 35:
        signals.append({"check": "Texture sharpness", "status": "WARN", "detail": f"Low sharpness ({sharpness:.1f}) — possible print/blur/screen recapture."})
        risk_flags += 1
    else:
        signals.append({"check": "Texture sharpness", "status": "PASS", "detail": f"Sharpness adequate ({sharpness:.1f})."})

    if glare > 0.15:
        signals.append({"check": "Specular screen glare", "status": "WARN", "detail": f"Elevated bright glare ({glare * 100:.1f}%) — possible screen replay or flash."})
        risk_flags += 1
    else:
        signals.append({"check": "Specular screen glare", "status": "PASS", "detail": f"Low glare ({glare * 100:.1f}%)."})

    if color_std < 3.5:
        signals.append({"check": "Chromatic naturalness", "status": "WARN", "detail": "Very low color variance — check for monochrome/printed photo."})
        risk_flags += 1
    else:
        signals.append({"check": "Chromatic naturalness", "status": "PASS", "detail": "Natural color variation observed."})

    if min(h, w) < 200:
        signals.append({"check": "Selfie resolution", "status": "WARN", "detail": f"Low resolution ({w}x{h}px)."})
        risk_flags += 1

    score = max(0.0, min(1.0, 1.0 - risk_flags * 0.22))
    if risk_flags == 0:
        status = "HEURISTIC_PASS"
    elif risk_flags == 1:
        status = "INCONCLUSIVE"
    else:
        status = "MANUAL_CHECK_RECOMMENDED"

    return {
        "performed": True,
        "status": status,
        "score": round(score, 3),
        "certified_pad": False,
        "method": "passive_texture_heuristic_non_certified",
        "signals": signals,
        "disclaimer": "Basic passive heuristic only — not certified PAD liveness. Human review is required for high-assurance decisions.",
    }


def _cosine_similarity_embedding(img_a_bgr: np.ndarray, img_b_bgr: np.ndarray) -> tuple[float | None, str | None, str | None]:
    """Use InsightFace or DeepFace when genuinely installed."""
    if settings.face_provider == "deepface":
        try:
            from deepface import DeepFace  # type: ignore

            res = DeepFace.verify(img_a_bgr, img_b_bgr, model_name="ArcFace", enforce_detection=True)
            dist = float(res.get("distance", 1.0))
            sim = max(0.0, min(1.0, 1.0 - dist))
            return sim, "deepface_arcface", None
        except Exception as exc:
            return None, "deepface_arcface", str(exc)
    if settings.face_provider == "insightface":
        try:
            from insightface.app import FaceAnalysis  # type: ignore

            app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
            app.prepare(ctx_id=0, det_size=(640, 640))
            fa = app.get(img_a_bgr)
            fb = app.get(img_b_bgr)
            if not fa:
                return None, "insightface_arcface", "No face detected in document."
            if not fb:
                return None, "insightface_arcface", "No face detected in selfie."
            ea, eb = fa[0].normed_embedding, fb[0].normed_embedding
            sim = float(np.clip(np.dot(ea, eb), 0.0, 1.0))
            return sim, "insightface_arcface", None
        except Exception as exc:
            return None, "insightface_arcface", str(exc)
    return None, None, None


def compare_faces(document_img: np.ndarray, selfie_path: str) -> dict[str, Any]:
    """
    Compare face on identity document against submitted selfie, with clear status codes,
    thresholds, failure states, passive liveness indicators, and human-oversight disclaimer.
    """
    selfie = _load_bgr(selfie_path)
    if selfie is None:
        return {
            "performed": False,
            "status": "IMAGE_READ_ERROR",
            "similarity": None,
            "confidence_band": "UNAVAILABLE",
            "provider": settings.face_provider,
            "biometric_grade": False,
            "liveness": {"performed": False, "status": "UNAVAILABLE", "certified_pad": False, "signals": []},
            "thresholds": {"match": settings.face_match_threshold, "review": settings.face_review_threshold},
            "notes": "Could not decode selfie image file.",
            "disclaimer": "Verification could not be completed; this is NOT evidence of mismatch or fraud.",
        }

    liveness = assess_passive_liveness_heuristic(selfie)

    # 1. Try validated embedding provider if configured and installed
    emb_sim, emb_provider, emb_err = _cosine_similarity_embedding(document_img, selfie)
    if emb_sim is not None and emb_provider is not None:
        if emb_sim >= settings.face_match_threshold:
            status = "MATCH_CANDIDATE"
            band = "HIGH"
        elif emb_sim >= settings.face_review_threshold:
            status = "INCONCLUSIVE"
            band = "MEDIUM"
        else:
            status = "BELOW_THRESHOLD"
            band = "LOW"
        return {
            "performed": True,
            "status": status,
            "similarity": round(emb_sim, 4),
            "confidence_band": band,
            "provider": emb_provider,
            "biometric_grade": True,
            "liveness": liveness,
            "thresholds": {"match": settings.face_match_threshold, "review": settings.face_review_threshold},
            "notes": f"Embedding similarity ({emb_sim:.2f}) computed using {emb_provider}. Human review remains required.",
            "disclaimer": "Biometric similarity is probabilistic and never conclusive proof of identity or wrongdoing.",
        }

    # 2. Check OpenCV availability for honest local fallback
    if not (CV2_AVAILABLE and cv2 is not None and _get_haar_cascade() is not None):
        return {
            "performed": False,
            "status": "PROVIDER_UNAVAILABLE",
            "similarity": None,
            "confidence_band": "UNAVAILABLE",
            "provider": emb_provider or "none",
            "biometric_grade": False,
            "liveness": liveness,
            "thresholds": {"match": settings.face_match_threshold, "review": settings.face_review_threshold},
            "notes": emb_err or "No face-matching backend is installed on this host (install insightface, deepface, or opencv).",
            "disclaimer": "Unavailable biometric engine is NOT treated as fraud or mismatch. Perform manual visual comparison.",
        }

    doc_faces = _detect_faces_bgr(document_img)
    selfie_faces = _detect_faces_bgr(selfie)

    if len(doc_faces) == 0:
        return {
            "performed": False,
            "status": "NO_FACE_DETECTED_IN_DOCUMENT",
            "similarity": None,
            "confidence_band": "UNAVAILABLE",
            "provider": "opencv_haar_ssim_heuristic",
            "biometric_grade": False,
            "liveness": liveness,
            "thresholds": {"match": settings.face_match_threshold, "review": settings.face_review_threshold},
            "notes": "No frontal face was detected on the document image. Perform manual visual inspection.",
            "disclaimer": "Detection failure is NOT proof of tampering or fraud.",
        }
    if len(selfie_faces) == 0:
        return {
            "performed": False,
            "status": "NO_FACE_DETECTED_IN_SELFIE",
            "similarity": None,
            "confidence_band": "UNAVAILABLE",
            "provider": "opencv_haar_ssim_heuristic",
            "biometric_grade": False,
            "liveness": liveness,
            "thresholds": {"match": settings.face_match_threshold, "review": settings.face_review_threshold},
            "notes": "No frontal face was detected in the selfie. Request a clearer front-facing photo.",
            "disclaimer": "Detection failure is NOT proof of mismatch or fraud.",
        }
    if len(selfie_faces) > 1:
        return {
            "performed": False,
            "status": "MULTIPLE_FACES_IN_SELFIE",
            "similarity": None,
            "confidence_band": "UNAVAILABLE",
            "provider": "opencv_haar_ssim_heuristic",
            "biometric_grade": False,
            "liveness": liveness,
            "thresholds": {"match": settings.face_match_threshold, "review": settings.face_review_threshold},
            "notes": f"Detected {len(selfie_faces)} faces in selfie. Submit a single-subject photo.",
            "disclaimer": "Multiple faces require re-capture or manual verification.",
        }

    dx, dy, dw, dh = doc_faces[0]
    sx, sy, sw, sh = selfie_faces[0]
    doc_crop = cv2.resize(cv2.cvtColor(document_img[dy : dy + dh, dx : dx + dw], cv2.COLOR_BGR2GRAY), (160, 160))
    self_crop = cv2.resize(cv2.cvtColor(selfie[sy : sy + sh, sx : sx + sw], cv2.COLOR_BGR2GRAY), (160, 160))
    doc_crop = cv2.equalizeHist(doc_crop)
    self_crop = cv2.equalizeHist(self_crop)

    if SKIMAGE_AVAILABLE and ssim is not None:
        sim_val = float(ssim(doc_crop, self_crop))
    else:
        a = doc_crop.astype(np.float32).flatten()
        b = self_crop.astype(np.float32).flatten()
        a -= a.mean()
        b -= b.mean()
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        sim_val = float(np.dot(a, b) / denom) if denom > 0 else 0.0

    sim_val = max(0.0, min(1.0, sim_val))
    # Clearly label as non-biometric heuristic prototype check
    if sim_val >= settings.face_match_threshold:
        status = "MATCH_CANDIDATE_HEURISTIC"
        band = "HEURISTIC_ONLY"
    elif sim_val >= settings.face_review_threshold:
        status = "INCONCLUSIVE"
        band = "LOW"
    else:
        status = "BELOW_THRESHOLD_HEURISTIC"
        band = "LOW"

    return {
        "performed": True,
        "status": status,
        "similarity": round(sim_val, 4),
        "confidence_band": band,
        "provider": "opencv_haar_ssim_heuristic",
        "biometric_grade": False,
        "liveness": liveness,
        "thresholds": {"match": settings.face_match_threshold, "review": settings.face_review_threshold},
        "notes": (
            f"Heuristic visual similarity {sim_val:.2f} (NOT production biometric ArcFace/FaceNet). "
            "Human visual verification is mandatory before relying on this signal."
        ),
        "disclaimer": (
            "Prototype Haar+SSIM comparison is sensitive to lighting, pose, and age; "
            "never treat a score or automated mismatch as conclusive proof of identity or wrongdoing."
        ),
    }
