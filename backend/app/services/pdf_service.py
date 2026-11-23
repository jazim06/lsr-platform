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
        """
        The document's own registration number, execution date and Sub-Registrar office.
        A value that cannot be read reliably stays empty (ADR-0001). The first real deed showed why:
        taking the first "Document No." gave a cited power of attorney's number, and the first date
        gave a parent deed's date (P1-18).
        """
        metadata = {"registration_number": None, "doc_date": None, "sub_registrar_office": None}
        pages = [pg for pg in re.split(r"\n?--- PAGE \d+ ---\n", text) if pg.strip()] or [text]

        # Own number: the Sub-Registrar's seal repeats it on most pages; cited numbers appear once or twice.
        per_page: Dict[str, int] = {}
        for page_text in pages:
            for num in {f"{int(n)}/{y}" for n, y in re.findall(r"(?<![\d/])(\d{2,6})\s*/\s*((?:19|20)\d{2})(?!\d)", page_text)}:
                per_page[num] = per_page.get(num, 0) + 1
        threshold = max(3, int(0.4 * len(pages)))
        frequent = sorted((c, n) for n, c in per_page.items() if c >= threshold)
        if frequent:
            metadata["registration_number"] = frequent[-1][1]
        else:
            # A number in the document's own header ("DOCUMENT NO. KRI-1-08921-2016-17" at the top of page 1).
            # Numbers inside recitals ("registered as Document No. 4711/2014") refer to other deeds and are skipped.
            head = pages[0][:800] if pages else ""
            m = re.search(r"(?:Document|Doc|Registration)\s*(?:No\.?|Number|#)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9\-/]{3,27})",
                          head, re.IGNORECASE)
            if m and not re.search(r"(registered\s+as|dated|attorney|vide)\W+(?:\w+\W+){0,3}$", head[:m.start()], re.IGNORECASE):
                metadata["registration_number"] = m.group(1).strip()

        # Execution date: "executed ... on this 23rd day of October 2013", or a labelled date.
        month = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
        for pattern in (
            rf"executed\b[^.]{{0,60}}?\bon\s+(?:this\s+)?(\d{{1,2}}(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?{month}[\s,]+\d{{4}})",
            rf"(?:date\s+of\s+execution|executed\s+on)\s*[:\-]?\s*(\d{{1,2}}[/\-.]\d{{1,2}}[/\-.]\d{{4}})",
            rf"(?:date\s+of\s+execution|executed\s+on)\s*[:\-]?\s*(\d{{1,2}}(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?{month}[\s,]+\d{{4}})",
            rf"(?<!dated\s)(?<!dated\.\s)\bon\s+this\s+(\d{{1,2}}(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?{month}[\s,]+\d{{4}})",
            rf"(?m)^\s*Date\s*[:\-]\s*(\d{{1,2}}(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?{month}[\s,]+\d{{4}}|\d{{1,2}}[/\-.]\d{{1,2}}[/\-.]\d{{4}})",
        ):
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                metadata["doc_date"] = re.sub(r"\s+", " ", m.group(1)).strip()
                break

        # Sub-Registrar office: "SRO Saidapet" or "Sub Registrar at / of Saidapet".
        for pattern in (r"\bS\.?\s?R\.?\s?O\.?[,]?\s+(?:of\s+)?([A-Z][a-z]{3,}(?:\s[A-Z][a-z]{3,})?)",
                        r"Sub[- ]?Registrar(?:\s+Office)?\s*,?\s*(?:at|of)\s+([A-Z][a-z]{3,}(?:\s[A-Z][a-z]{3,})?)"):
            m = re.search(pattern, text)
            if m and m.group(1).lower() not in {"office", "the", "this"}:
                metadata["sub_registrar_office"] = m.group(1).strip()
                break
        return metadata


pdf_service = PdfService()
