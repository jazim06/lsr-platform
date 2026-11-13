import re
import logging
from typing import List, Dict, Any, Tuple, Optional

try:
    import pymupdf as fitz
except ImportError:
    import fitz

from app.services import ocr_service

logger = logging.getLogger(__name__)

# A page keeps its own text layer when it has at least this much real text (P1-04, R-02).
# Letters are counted with str.isalpha(), which includes Tamil letters; the old check counted
# only a-zA-Z0-9, so a clean Tamil PDF was sent to OCR and its text destroyed.
TEXT_LAYER_MIN_LETTERS = 25
TEXT_LAYER_MIN_WORDS = 5


# Signs of a broken text layer: the PDF shows Tamil correctly, but its fonts map glyphs to the
# wrong characters, so extraction yields "தȟǛநாȅ அரǹ". Such pages must be OCR'd, not kept.
_GARBLE_CHARS = re.compile(r"[\u0180-\u02AF\uE000-\uF8FF\uFFFD\x00-\x08\x0E-\x1F]")
_TAMIL = re.compile(r"[\u0B80-\u0BFF]")
_LATIN_LETTER = re.compile(r"[A-Za-z\u00C0-\u024F]")
GARBLE_MAX_CHAR_SHARE = 0.02
GARBLE_MAX_MIXED_WORD_SHARE = 0.10


def text_layer_is_garbled(text: str) -> bool:
    letters = sum(ch.isalpha() for ch in text or "")
    if not letters:
        return False
    if len(_GARBLE_CHARS.findall(text)) / letters > GARBLE_MAX_CHAR_SHARE:
        return True
    words = (text or "").split()
    mixed = sum(1 for w in words if _TAMIL.search(w) and _LATIN_LETTER.search(w))
    return bool(words) and mixed / len(words) > GARBLE_MAX_MIXED_WORD_SHARE


def has_usable_text_layer(text: str) -> bool:
    letters = sum(ch.isalpha() for ch in text or "")
    words = [w for w in (text or "").split() if any(ch.isalpha() for ch in w)]
    return (letters >= TEXT_LAYER_MIN_LETTERS and len(words) >= TEXT_LAYER_MIN_WORDS
            and not text_layer_is_garbled(text))


def get_ocr_engine():
    """Kept for callers of the old API: the RapidOCR instance, or None."""
    return ocr_service._rapidocr()


class PdfService:
    @staticmethod
    def needs_ocr(file_bytes: bytes) -> bool:
        """True when at least one page has no usable text layer (a scan), so reading will be slow."""
        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
        except Exception:
            return False  # unreadable bytes fail fast; nothing to OCR
        try:
            if doc.is_encrypted:
                return False
            return any(not has_usable_text_layer(page.get_text("text")) for page in doc)
        except Exception:
            # Corrupt files can open lazily and fail on the first page; extraction then marks them Failed.
            return False
        finally:
            doc.close()

    @staticmethod
    def read_page(page, page_num: int) -> Dict[str, Any]:
        """Reads one page (see _read_page_text) and, for scanned pages, rates the scan (P1-14)."""
        result = PdfService._read_page_text(page, page_num)
        # Word positions from Tesseract (primary or cross-check reading), for highlighting (P1-17).
        tess = result.get("crosscheck_text") if result["ocr_engine"] == ocr_service.GEMINI else result["raw_text"]
        result["ocr_words"] = getattr(tess, "words", None) or None
        result["scan_quality"] = None
        if result["ocr_engine"] != ocr_service.TEXT_LAYER:
            try:
                result["scan_quality"], _ = ocr_service.scan_quality(page)
            except Exception as err:  # noqa: BLE001 - a rating failure must not lose the text
                logger.warning(f"[PdfService] Scan quality check failed on page {page_num}: {err}")
        return result

    @staticmethod
    def _read_page_text(page, page_num: int) -> Dict[str, Any]:
        """
        Reads one page. Returns raw_text, the engine that produced it, Tesseract's text when a
        cloud engine read the page (kept for the cross-check, ADR-0004), and a confidence that
        is only set where it is measured: 1.0 for the PDF's own text layer, 0.0 when nothing
        was read, and None for OCR (per-page OCR accuracy is not measured, R-36).
        """
        text = page.get_text("text").strip()
        if has_usable_text_layer(text):
            return {"page_number": page_num, "raw_text": text, "ocr_applied": False,
                    "ocr_engine": ocr_service.TEXT_LAYER, "crosscheck_text": None, "confidence": 1.0}

        tess_text: Optional[str] = None
        if ocr_service.tessdata_dir():
            try:
                tess_text = ocr_service.tesseract_page(page) or None
            except Exception as err:  # noqa: BLE001
                logger.warning(f"[PdfService] Tesseract failed on page {page_num}: {err}")

        if ocr_service.cloud_engine() == ocr_service.GEMINI:
            try:
                cloud_text = ocr_service.gemini_page(page)
                return {"page_number": page_num, "raw_text": cloud_text, "ocr_applied": True,
                        "ocr_engine": ocr_service.GEMINI, "crosscheck_text": tess_text, "confidence": None}
            except Exception as err:  # noqa: BLE001
                logger.warning(f"[PdfService] Gemini OCR failed on page {page_num}: {err}; using Tesseract.")

        if tess_text:
            return {"page_number": page_num, "raw_text": tess_text, "ocr_applied": True,
                    "ocr_engine": ocr_service.TESSERACT, "crosscheck_text": None, "confidence": None}

        if not ocr_service.tessdata_dir():
            # Last resort: English-only. Labelled so nobody mistakes it for a Tamil reading.
            try:
                rapid_text = ocr_service.rapidocr_page(page)
                if rapid_text:
                    return {"page_number": page_num, "raw_text": rapid_text, "ocr_applied": True,
                            "ocr_engine": ocr_service.RAPIDOCR, "crosscheck_text": None, "confidence": None}
            except Exception as err:  # noqa: BLE001
                logger.warning(f"[PdfService] RapidOCR failed on page {page_num}: {err}")

        return {"page_number": page_num,
                "raw_text": text or f"[Scanned page {page_num}: no text could be read. Check the page image.]",
                "ocr_applied": False, "ocr_engine": ocr_service.NOT_READ, "crosscheck_text": None,
                "confidence": 0.0}

    @staticmethod
    def extract_pages_and_metadata(pdf_bytes: bytes) -> Tuple[int, List[Dict[str, Any]], Dict[str, Any]]:
        """
        Extracts page-by-page text (text layer, else OCR; see read_page) and parses deed metadata.
        JPEG/PNG/TIFF images open through PyMuPDF as one-page documents.
        """
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        except Exception as e:
            logger.warning(f"[PdfService] Failed to parse as PDF stream: {e}. Treating as unreadable.")
            # Bytes PyMuPDF cannot open at all (real JPEG/PNG/TIFF images do open and are OCR'd).
            return 1, [{"page_number": 1, "raw_text": "[Non-PDF or Scanned Binary Document]", "ocr_applied": False,
                        "ocr_engine": ocr_service.NOT_READ, "crosscheck_text": None, "confidence": 0.0}], {}

        if doc.is_encrypted:
            logger.warning("[PdfService] Document is password-encrypted.")
            return len(doc), [{"page_number": 1, "raw_text": "[Encrypted PDF - Decryption required for OCR]",
                               "ocr_applied": False, "ocr_engine": ocr_service.NOT_READ, "crosscheck_text": None,
                               "confidence": 0.0}], {}

        page_count = len(doc)
        pages_data = [PdfService.read_page(doc[i], i + 1) for i in range(page_count)]
        combined_text = "".join(f"\n--- PAGE {p['page_number']} ---\n{p['raw_text']}" for p in pages_data)
        metadata = PdfService._extract_legal_metadata(combined_text)
        return page_count, pages_data, metadata

    @staticmethod
    def _extract_legal_metadata(text: str) -> Dict[str, Any]:
        """Extracts registration number, date, and SRO using regex."""
        metadata = {
            "registration_number": None,
            "doc_date": None,
            "sub_registrar_office": None,
        }

        # Look for Doc No / Registration patterns (e.g. KRI-1-08921-2016-17 or 8921/2016)
        reg_match = re.search(r"(?:Document|Doc|Registration)\s*(?:No\.?|Number|#)?\s*[:\-]?\s*([A-Za-z0-9\-\/]{4,28})", text, re.IGNORECASE)
        if reg_match:
            metadata["registration_number"] = reg_match.group(1).strip()

        # Look for Date (e.g. 14th day of October 2016 or 14/10/2016)
        date_match = re.search(r"(\d{1,2}(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s,]+\d{4})", text, re.IGNORECASE)
        if date_match:
            metadata["doc_date"] = date_match.group(1).strip()
        else:
            num_date = re.search(r" (\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{4}) ", text)
            if num_date:
                metadata["doc_date"] = num_date.group(1).strip()

        # Look for Sub-Registrar
        sro_pattern = r"Sub[- ]Registrar(?:\s+Office)?(?:\s+of\s+)?([A-Za-z\s,]+?)(?:\.|;|\n|,|$)"
        sro_match = re.search(sro_pattern, text, re.IGNORECASE)
        if sro_match:
            sro_name = sro_match.group(1).strip()
            if len(sro_name) < 50:
                metadata["sub_registrar_office"] = sro_name
        return metadata


pdf_service = PdfService()
