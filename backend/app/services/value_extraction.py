"""
Machine-read values (P1-16, ADR-0004).

Pulls the values title scrutiny depends on out of page text, in English and Tamil: dates,
survey numbers, document numbers, patta numbers and extents. Each value keeps its page, the
engine that read it and a cross-check result. When a cloud engine read the page, the value
must also appear in Tesseract's reading of the same page, or it is marked "disagrees" (R-39).
Nothing here is confirmed: the advocate confirms or corrects each value against the page.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.services.ai_scrutiny_service import _DATE_ANY

KIND_LABELS = {
    "date": "Date",
    "survey_number": "Survey No.",
    "document_number": "Document No.",
    "patta_number": "Patta No.",
    "extent": "Extent",
}

# Tamil Nadu survey numbers use "/" for sub-divisions (142/3A); a hyphen usually starts the extent.
_NUM_ID = r"[0-9]{1,5}(?:\s*/\s*[0-9A-Za-z]{1,6}){0,3}"
PATTERNS: Dict[str, re.Pattern] = {
    "date": re.compile(rf"(?<![0-9])({_DATE_ANY})(?![0-9])", re.IGNORECASE),
    "survey_number": re.compile(
        rf"(?:Survey\s*(?:No|Number)s?\.?|S\.\s*No\.?|R\.?\s*S\.?\s*No\.?|T\.?\s*S\.?\s*No\.?|புல\s*எண்)\s*[:\-]?\s*({_NUM_ID})",
        re.IGNORECASE),
    "document_number": re.compile(
        r"(?:Document\s*No\.?|Doc\.?\s*No\.?|ஆவண\s*எண்)\s*[:\-]?\s*([0-9]{1,6}\s*/\s*(?:19|20)[0-9]{2})", re.IGNORECASE),
    "patta_number": re.compile(r"(?:Patta\s*No\.?|பட்டா\s*எண்)\s*[:\-]?\s*([0-9]{1,6})", re.IGNORECASE),
    "extent": re.compile(
        r"(?<![0-9.])([0-9]+(?:[.,][0-9]+)?\s*(?:sq\.?\s*ft\.?|square\s*feet|sq\.?\s*m(?:etres?|eters?)?\.?|acres?|cents?|"
        r"hectares?|ares\b|ஏக்கர்|சென்ட்|ஹெக்டேர்|ஏர்ஸ்|சதுர\s*அடி|சதுர\s*மீட்டர்))",
        re.IGNORECASE),
}


def normalise(value: str) -> str:
    return re.sub(r"\s+", "", value or "").lower()


def _context(text: str, start: int, end: int, width: int = 60) -> str:
    return re.sub(r"\s+", " ", text[max(0, start - width):min(len(text), end + width)]).strip()


def extract_from_pages(pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    pages: dicts with page_number, raw_text, ocr_engine, crosscheck_text.
    Returns one entry per distinct (kind, value) per document, at the first page it appears on.
    """
    found: List[Dict[str, Any]] = []
    seen = set()
    for page in pages:
        text = page.get("raw_text") or ""
        engine = page.get("ocr_engine") or "legacy"
        if engine == "none" or not text.strip():
            continue
        cross = normalise(page.get("crosscheck_text") or "")
        for kind, pattern in PATTERNS.items():
            for m in pattern.finditer(text):
                value = m.group(1).strip().rstrip(".,;")
                key = (kind, normalise(value))
                if not value or key in seen:
                    continue
                seen.add(key)
                if engine == "text_layer":
                    crosscheck = "exact"
                elif cross:
                    crosscheck = "agrees" if normalise(value) in cross else "disagrees"
                else:
                    crosscheck = "single_engine"
                found.append({"page_number": page["page_number"], "kind": kind, "value": value,
                              "context": _context(text, m.start(), m.end()), "engine": engine,
                              "crosscheck": crosscheck})
    return found


def locate(page, value: str) -> Optional[List[float]]:
    """Position of a value on a page with a text layer, for highlighting; None when not found."""
    try:
        hits = page.search_for(value)
    except Exception:  # noqa: BLE001
        return None
    if not hits:
        return None
    r = hits[0]
    return [round(r.x0, 1), round(r.y0, 1), round(r.x1, 1), round(r.y1, 1)]


def locate_in_words(words: Optional[List[list]], value: str, max_window: int = 8) -> Optional[List[float]]:
    """
    Position of a value on a scanned page from Tesseract's word boxes (P1-17): the shortest run of
    consecutive words whose text, without spaces, contains the value. None when Tesseract did not read it.
    """
    target = normalise(value)
    if not words or not target:
        return None
    best = None
    for i in range(len(words)):
        joined = ""
        for j in range(i, min(i + max_window, len(words))):
            joined += normalise(str(words[j][4]))
            if target in joined:
                if best is None or (j - i) < (best[1] - best[0]):
                    best = (i, j)
                break
    if best is None:
        return None
    run = words[best[0]:best[1] + 1]
    return [min(w[0] for w in run), min(w[1] for w in run), max(w[2] for w in run), max(w[3] for w in run)]
