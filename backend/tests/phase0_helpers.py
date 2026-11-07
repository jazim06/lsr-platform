"""Shared helpers for the Phase 0 tests (docs/phases/phase-0-stop-the-bleeding.md)."""
import re

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz


def pdf_text(pdf_bytes: bytes) -> str:
    """All text of a PDF with whitespace collapsed, for phrase assertions."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    return re.sub(r"\s+", " ", " ".join(page.get_text() for page in doc))


def make_text_pdf(*lines: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 72
    for line in lines:
        page.insert_text((72, y), line)
        y += 20
    data = doc.tobytes()
    doc.close()
    return data


def new_case(client, **overrides) -> str:
    payload = {
        "borrowerName": "Phase Zero Borrower",
        "bankName": "Indian Bank",
        "branch": "T. Nagar",
        "loanAmount": "40,00,000",
        "propertyAddress": "Plot 7, Velachery, Chennai",
        "surveyNumber": "142/3A",
    }
    payload.update(overrides)
    res = client.post("/api/v1/cases", json=payload)
    assert res.status_code == 201, res.text
    return res.json()["id"]
