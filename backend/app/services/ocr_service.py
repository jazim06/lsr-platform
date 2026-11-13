"""
OCR engines for scanned pages (P1-04, ADR-0004).

- tesseract: local, built into PyMuPDF, Tamil + English. The default reader, and the
  cross-check when a cloud engine reads the page.
- gemini: cloud vision model. Reads Tamil best (97% of answer-key terms) but can write values
  where the image is blurred (R-39), so its text is stored together with Tesseract's.
  Only used when OCR_CLOUD_ENGINE=gemini (off until the data-handling decision, P1-09).
- rapidocr: last resort when Tesseract's language files are missing. It has no Tamil model
  and its confidence is meaningless on Tamil (R-36); pages it reads are labelled English-only.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
REQUIRED_TESSDATA = ("tam.traineddata", "eng.traineddata")

# Values stored in document_pages.ocr_engine
TEXT_LAYER = "text_layer"
TESSERACT = "tesseract"
GEMINI = "gemini"
RAPIDOCR = "rapidocr"
NOT_READ = "none"

GEMINI_OCR_PROMPT = """Transcribe all text in this document image exactly as printed, in reading order.
- Keep the original language and script: Tamil stays Tamil, English stays English. Do not translate.
- Keep numbers, dates and punctuation exactly as printed.
- For tables, write one row per line with cells separated by " | ".
- Where text is blurred, cut off or unreadable, write [unclear]. Never guess or fill in missing text.
- Output only the transcription, with no commentary."""

_rapidocr_instance = None


def tessdata_dir() -> Optional[str]:
    """The folder with Tamil and English Tesseract models, or None when they are missing."""
    candidate = Path(settings.TESSDATA_DIR) if settings.TESSDATA_DIR else BACKEND_DIR / "tessdata"
    if all((candidate / name).is_file() for name in REQUIRED_TESSDATA):
        return str(candidate)
    return None


def cloud_engine() -> Optional[str]:
    """The cloud OCR engine to use, or None. Needs both the switch and an API key."""
    engine = (settings.OCR_CLOUD_ENGINE or "").strip().lower()
    if engine == GEMINI and (settings.GEMINI_API_KEY or "").strip():
        return GEMINI
    return None


def ocr_status() -> dict:
    return {"tesseract": tessdata_dir() is not None, "cloud": cloud_engine()}


def _render_dpi(page, target_width_px: int) -> int:
    """DPI that renders the page about target_width_px wide (images open with 1 pt = 1 px)."""
    width_in = max(page.rect.width / 72.0, 0.1)
    return int(min(400, max(72, target_width_px / width_in)))


class OcrText(str):
    """OCR text that also carries word positions: [[x0, y0, x1, y1, word], ...] in page points (P1-17)."""
    words: list = []


def tesseract_page(page) -> str:
    tess = tessdata_dir()
    if not tess:
        raise RuntimeError("Tesseract language files (tam, eng) not found")
    # About 300 DPI for an A4 scan; images (1 pt = 1 px) are enlarged about 2x. Measured on the
    # public TN samples: 150 DPI on images read 72% of Tamil terms, 300 DPI only 65% (eval, 2026-11-07).
    dpi = max(150, _render_dpi(page, 2500))
    tp = page.get_textpage_ocr(language=settings.OCR_TESSERACT_LANGS, dpi=dpi, full=True, tessdata=tess)
    text = OcrText(page.get_text(textpage=tp).strip())
    # Word positions let the Check Values page outline a value on a scanned page (P1-17).
    text.words = [[round(w[0], 1), round(w[1], 1), round(w[2], 1), round(w[3], 1), w[4]]
                  for w in page.get_text("words", textpage=tp)]
    return text


def gemini_page(page) -> str:
    """Reads one page image with Gemini, trying the model chain. Raises when no model answers."""
    from google import genai
    from google.genai import types
    from app.services.ai_scrutiny_service import classify_gemini_error, gemini_model_chain

    png = page.get_pixmap(dpi=_render_dpi(page, 1800)).tobytes("png")
    timeout_ms = int(max(5.0, float(settings.OCR_CLOUD_TIMEOUT_SECONDS)) * 1000)
    client = genai.Client(api_key=settings.GEMINI_API_KEY.strip(), http_options=types.HttpOptions(timeout=timeout_ms))
    contents = [types.Part.from_bytes(data=png, mime_type="image/png"), GEMINI_OCR_PROMPT]
    last_err: Optional[Exception] = None
    for model in gemini_model_chain():
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=model, contents=contents, config=types.GenerateContentConfig(temperature=0.0))
                text = (resp.text or "").strip()
                if text:
                    return text
                break
            except Exception as err:  # noqa: BLE001 - classified below
                last_err, action = err, classify_gemini_error(err)
                if action == "retry" and attempt == 0:
                    time.sleep(2.0)
                    continue
                if action == "stop":
                    raise
                break
    raise RuntimeError(f"no Gemini model read the page: {last_err}")


def _rapidocr():
    global _rapidocr_instance
    if _rapidocr_instance is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _rapidocr_instance = RapidOCR()
        except Exception as err:  # noqa: BLE001
            logger.warning(f"[OCR] RapidOCR unavailable: {err}")
            _rapidocr_instance = False
    return _rapidocr_instance or None


def rapidocr_page(page) -> str:
    engine = _rapidocr()
    if engine is None:
        raise RuntimeError("RapidOCR unavailable")
    result, _ = engine(page.get_pixmap(dpi=150).tobytes("png"))  # 150 DPI, as before P1-04
    return "\n".join(str(item[1]).strip() for item in (result or []) if len(item) > 1 and str(item[1]).strip())


# ---------------------------------------------------------------- scan quality (P1-14)
# Calibrated on the public TN samples (2026-11-07): original scans 400-16000, Gaussian-blurred
# copies 3-290, low-resolution copies 11-800, a soft phone photo of a stamp-paper deed 50.
# Conservative on purpose: a "poor" page only produces a draft query for the advocate.
SHARPNESS_POOR_BELOW = 150.0
INK_BLANK_BELOW = 0.003  # share of dark pixels; less than this is a blank or nearly blank page
QUALITY_GOOD, QUALITY_POOR, QUALITY_BLANK = "good", "poor", "blank"


def scan_quality(page) -> tuple:
    """
    Returns (quality, sharpness) for a scanned page: the variance of the Laplacian around the
    ink, at a fixed 1600 px width. Blurred, faint or low-resolution scans score low.
    """
    import numpy as np
    zoom = 1600.0 / max(page.rect.width, 1.0)
    pix = page.get_pixmap(matrix=__import__("pymupdf").Matrix(zoom, zoom), colorspace="gray", alpha=False)
    g = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)[:, :pix.width].astype(np.float64)
    if g.size == 0:
        return QUALITY_BLANK, 0.0
    # "Marks" are anything visibly darker than paper (< 200), so a washed-out, blurred page of
    # grey smudges counts as poor, not blank. Sharpness is measured around those marks.
    marks = g < 200
    if float(marks.mean()) < INK_BLANK_BELOW:
        return QUALITY_BLANK, 0.0
    lap = g[1:-1, :-2] + g[1:-1, 2:] + g[:-2, 1:-1] + g[2:, 1:-1] - 4.0 * g[1:-1, 1:-1]
    dark = marks[1:-1, 1:-1]
    near = np.zeros_like(dark)
    for dy in range(-2, 3):  # 5x5 neighbourhood of the ink: text edges, not blank paper
        for dx in range(-2, 3):
            near |= np.roll(np.roll(dark, dy, axis=0), dx, axis=1)
    sharpness = float(lap[near].var()) if near.any() else 0.0
    return (QUALITY_POOR if sharpness < SHARPNESS_POOR_BELOW else QUALITY_GOOD), round(sharpness, 1)
