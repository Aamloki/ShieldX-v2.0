from __future__ import annotations

import os
from pathlib import Path
from typing import Any

# Lazy engine cache keyed by language
_ENGINE_CACHE: dict[str, Any] = {}
_IMPORT_ERROR: str | None = None

PADDLE_LANG_MAP = {
    "eng": "en",
    "en": "en",
    "hin": "hi",
    "hi": "hi",
    "mar": "mr",
    "mr": "mr",
    "ben": "bn",
    "bn": "bn",
    "tam": "ta",
    "ta": "ta",
    "tel": "te",
    "te": "te",
    "guj": "gu",
    "gu": "gu",
    "kan": "ka",
    "kn": "ka",
    "mal": "ml",
    "ml": "ml",
    "pan": "pa",
    "pa": "pa",
    "ori": "or",
    "or": "or",
}


def is_paddle_available() -> bool:
    try:
        import paddleocr  # noqa: F401
        return True
    except Exception:
        return False


def _get_engine(lang: str = "en"):
    global _IMPORT_ERROR
    paddle_lang = PADDLE_LANG_MAP.get(lang.lower().split("+")[0], "en")
    if paddle_lang in _ENGINE_CACHE:
        return _ENGINE_CACHE[paddle_lang]
    try:
        os.environ.setdefault("FLAGS_enable_pir_api", "0")
        from paddleocr import PaddleOCR  # type: ignore

        engine = PaddleOCR(
            lang=paddle_lang,
            device="cpu",
            enable_mkldnn=False,
        )
        _ENGINE_CACHE[paddle_lang] = engine
        return engine
    except Exception as exc:
        _IMPORT_ERROR = str(exc)
        return None


def run_paddle_ocr(image_path: str, lang: str = "en") -> dict[str, Any]:
    path = Path(image_path)
    if not path.exists():
        return {
            "success": False,
            "text": "",
            "lines": [],
            "average_confidence": None,
            "detected_text_regions": 0,
            "error": f"File not found: {image_path}",
        }

    engine = _get_engine(lang)
    if engine is None:
        return {
            "success": False,
            "text": "",
            "lines": [],
            "average_confidence": None,
            "detected_text_regions": 0,
            "error": _IMPORT_ERROR or "PaddleOCR is not installed or unavailable.",
        }

    try:
        result = engine.predict(str(path))
        lines = []
        all_text = []
        confidence_values = []

        for page in result:
            data = page.json if hasattr(page, "json") else None
            if not data:
                continue
            res = data.get("res", {})
            texts = res.get("rec_texts", [])
            scores = res.get("rec_scores", [])
            boxes = res.get("rec_boxes", [])

            for index, text in enumerate(texts):
                text = str(text).strip()
                if not text:
                    continue
                confidence = None
                if index < len(scores):
                    try:
                        confidence = max(0.0, min(1.0, float(scores[index])))
                        confidence_values.append(confidence)
                    except (ValueError, TypeError):
                        confidence = None

                box = None
                if index < len(boxes):
                    try:
                        box = [int(v) for v in boxes[index]]
                    except (ValueError, TypeError):
                        box = None

                lines.append({"text": text, "confidence": confidence, "box": box})
                all_text.append(text)

        avg_conf = (sum(confidence_values) / len(confidence_values)) if confidence_values else None
        return {
            "success": True,
            "text": "\n".join(all_text),
            "lines": lines,
            "average_confidence": avg_conf,
            "detected_text_regions": len(lines),
            "error": None,
        }
    except Exception as exc:
        return {
            "success": False,
            "text": "",
            "lines": [],
            "average_confidence": None,
            "detected_text_regions": 0,
            "error": str(exc),
        }
