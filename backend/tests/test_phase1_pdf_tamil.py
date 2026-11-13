"""P1-08: Tamil prints correctly in generated PDFs; the chamber's place is printed."""
import pytest
from fastapi.testclient import TestClient

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz

from app.main import app
from app.services import ocr_service
from app.services import report_service as rs
from app.services.report_service import ReportService
from tests.phase0_helpers import new_case, pdf_text

client = TestClient(app)

TAMIL_REPORT = {
    "advocateName": "R. செல்வம்", "chamberName": "செல்வம் சட்ட அலுவலகம்",
    "chamberAddress": "12, இரண்டாவது தெரு, வேளச்சேரி, சென்னை - 600042",
    "chainOfTitleNarrative": "மூல ஆவணம்: 2005-ஆம் ஆண்டு செட்டில்மெண்ட் பத்திரம் எண் 567/2005.",
}
TAMIL_CASE = {"borrower_name": "முருகன்", "bank_name": "Indian Bank", "branch": "Velachery",
              "property_address": "மனை எண் 12, வேளச்சேரி கிராமம், சென்னை மாவட்டம்", "survey_number": "142/3A"}


def spans(pdf: bytes):
    doc = fitz.open(stream=pdf, filetype="pdf")
    for page in doc:
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                yield from line["spans"]


def test_pdfs_use_a_font_with_tamil_and_shaping_is_on():
    assert rs.tamil_shaping_available(), "uharfbuzz must be installed (requirements.txt)"
    pdf = ReportService.generate_lsr_pdf_bytes(TAMIL_REPORT, TAMIL_CASE, [])
    used = {s["font"] for s in spans(pdf) if s["text"].strip()}
    assert used and all(f.startswith("HindMadurai") for f in used), used


def test_modern_tamil_letters_not_the_pre_1978_ligatures():
    import uharfbuzz as hb
    from reportlab.pdfbase import ttfonts
    features = ttfonts.shapeFragWord.__defaults__[0]
    assert features.get("dlig") is False
    face = hb.Face(hb.Blob((rs.FONT_DIR / "HindMadurai-Regular.ttf").read_bytes()))
    font = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str("னை")
    buf.guess_segment_properties()
    hb.shape(font, buf, features)
    assert len(buf.glyph_infos) == 2, "னை must be the ை sign + ன, not one old-style ligature"


def test_tamil_is_refused_rather_than_printed_unshaped(monkeypatch):
    monkeypatch.setattr(rs, "tamil_shaping_available", lambda: False)
    with pytest.raises(rs.TamilPrintingUnavailable):
        ReportService.generate_lsr_pdf_bytes(TAMIL_REPORT, TAMIL_CASE, [])
    # English-only documents still print.
    assert ReportService.generate_lsr_pdf_bytes({"advocateName": "R. Selvam"}, {"borrower_name": "Murugan"}, [])


def test_bank_letter_prints_tamil():
    pdf = ReportService.generate_query_letter_pdf_bytes(
        {"advocateName": "R. செல்வம்"}, dict(TAMIL_CASE, case_number="LSR-2026-AB12"),
        [{"title": "வில்லங்கச் சான்று", "query_code": "Q-001", "approved_text": "30 ஆண்டுகளுக்கான வில்லங்கச் சான்று தேவை."}])
    assert {s["font"] for s in spans(pdf) if s["text"].strip()} <= {"HindMadurai-Regular", "HindMadurai-Bold"}


def test_tamil_in_the_pdf_reads_back_by_ocr():
    """End to end: the printed Tamil is shaped correctly enough for Tesseract to read it."""
    if ocr_service.tessdata_dir() is None:
        pytest.skip("Tesseract tam/eng models not installed (python -m app.tools.fetch_tessdata)")
    pdf = ReportService.generate_lsr_pdf_bytes(TAMIL_REPORT, TAMIL_CASE, [])
    page = fitz.open(stream=pdf, filetype="pdf")[0]
    png = page.get_pixmap(dpi=200).tobytes("png")
    from app.services.pdf_service import PdfService
    _, pages, _ = PdfService.extract_pages_and_metadata(png)
    text = "".join(pages[0]["raw_text"].split())
    for word in ("சென்னை", "வேளச்சேரி", "முருகன்", "செட்டில்மெண்ட்"):
        assert word in text, word


def test_place_from_the_profile_is_printed():
    client.put("/api/v1/profile/me", json={"place": "Chennai"})
    case_id = new_case(client)
    assert "Place: Chennai" in pdf_text(client.get(f"/api/v1/cases/{case_id}/report/export-pdf").content)
    client.put("/api/v1/profile/me", json={"place": ""})
    assert "Place: ____" in pdf_text(client.get(f"/api/v1/cases/{case_id}/report/export-pdf").content)


def test_profile_returns_place():
    client.put("/api/v1/profile/me", json={"place": "Madurai"})
    assert client.get("/api/v1/profile/me").json()["place"] == "Madurai"
    client.put("/api/v1/profile/me", json={"place": ""})
