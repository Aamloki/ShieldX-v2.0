from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ..core.config import settings

SARVAM_LANG_MAP = {
    "eng": "en-IN",
    "en": "en-IN",
    "en-in": "en-IN",
    "hin": "hi-IN",
    "hi": "hi-IN",
    "hi-in": "hi-IN",
    "ben": "bn-IN",
    "bn": "bn-IN",
    "bn-in": "bn-IN",
    "tam": "ta-IN",
    "ta": "ta-IN",
    "ta-in": "ta-IN",
    "tel": "te-IN",
    "te": "te-IN",
    "te-in": "te-IN",
    "mar": "mr-IN",
    "mr": "mr-IN",
    "mr-in": "mr-IN",
    "guj": "gu-IN",
    "gu": "gu-IN",
    "gu-in": "gu-IN",
    "kan": "kn-IN",
    "kn": "kn-IN",
    "kn-in": "kn-IN",
    "mal": "ml-IN",
    "ml": "ml-IN",
    "ml-in": "ml-IN",
    "pan": "pa-IN",
    "pa": "pa-IN",
    "pa-in": "pa-IN",
    "ori": "od-IN",
    "or": "od-IN",
    "od-in": "od-IN",
}

_client = None


def is_sarvam_available() -> bool:
    if not settings.sarvam_configured:
        return False
    try:
        import sarvamai  # noqa: F401
        return True
    except Exception:
        return False


def _get_client():
    global _client
    if _client is not None:
        return _client
    if not settings.sarvam_configured:
        return None
    try:
        from sarvamai import SarvamAI  # type: ignore

        _client = SarvamAI(api_subscription_key=settings.sarvam_api_key)
        return _client
    except Exception:
        return None


def _get_mime_type(file_path: str) -> str:
    suffix = Path(file_path).suffix.lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".pdf": "application/pdf",
    }.get(suffix, "application/octet-stream")


def run_sarvam_digitise(
    file_path: str,
    language: str = "en-IN",
    output_format: str = "md",
    timeout_seconds: int = 60,
    poll_interval: float = 2.0,
) -> dict[str, Any]:
    """
    Lazy-loaded Sarvam Document AI client. Never raises at import time when unconfigured.
    """
    client = _get_client()
    if client is None:
        return {
            "success": False,
            "configured": False,
            "text": "",
            "blocks": [],
            "pages": [],
            "job_id": None,
            "error": "Sarvam Document AI is not configured (SARVAM_API_KEY missing).",
        }

    path = Path(file_path)
    if not path.exists():
        return {
            "success": False,
            "configured": True,
            "text": "",
            "blocks": [],
            "pages": [],
            "job_id": None,
            "error": f"File not found: {file_path}",
        }

    sarvam_lang = SARVAM_LANG_MAP.get(language.lower().split("+")[0], "en-IN")
    mime_type = _get_mime_type(file_path)

    try:
        with path.open("rb") as file:
            job = client.doc_ai.digitise(
                file=[(path.name, file, mime_type)],
                language=sarvam_lang,
                output_format=output_format,
            )

        job_id = job.job_id
        start_time = time.time()

        while True:
            status = client.doc_ai.get_status(job_id=job_id)
            if status.status == "completed":
                break
            if status.status in {"failed", "cancelled", "canceled"}:
                return {
                    "success": False,
                    "configured": True,
                    "text": "",
                    "blocks": [],
                    "pages": [],
                    "job_id": job_id,
                    "error": f"Sarvam job ended with status: {status.status}",
                }
            if time.time() - start_time >= timeout_seconds:
                return {
                    "success": False,
                    "configured": True,
                    "text": "",
                    "blocks": [],
                    "pages": [],
                    "job_id": job_id,
                    "error": "Sarvam Document AI timed out.",
                }
            time.sleep(poll_interval)

        result = client.doc_ai.get_results(job_id=job_id)
        all_blocks, all_pages, all_text = [], [], []
        for document in result.documents or []:
            for page in document.pages or []:
                page_blocks = page.blocks or []
                page_text_parts = []
                for block in page_blocks:
                    text = str(block.get("text", "")).strip()
                    if not text:
                        continue
                    all_blocks.append(
                        {
                            "block_id": block.get("block_id"),
                            "text": text,
                            "layout_tag": block.get("layout_tag"),
                            "reading_order": block.get("reading_order"),
                            "coordinates": block.get("coordinates"),
                            "bbox_norm": block.get("bbox_norm"),
                        }
                    )
                    page_text_parts.append(text)
                page_text = "\n".join(page_text_parts)
                if page_text:
                    all_text.append(page_text)
                all_pages.append(
                    {
                        "page_number": getattr(page, "page_num", None),
                        "image_width": getattr(page, "image_width", None),
                        "image_height": getattr(page, "image_height", None),
                        "text": page_text,
                        "blocks": page_blocks,
                    }
                )

        return {
            "success": True,
            "configured": True,
            "text": "\n".join(all_text),
            "blocks": all_blocks,
            "pages": all_pages,
            "job_id": job_id,
            "error": None,
        }
    except Exception as exc:
        return {
            "success": False,
            "configured": True,
            "text": "",
            "blocks": [],
            "pages": [],
            "job_id": None,
            "error": str(exc),
        }
