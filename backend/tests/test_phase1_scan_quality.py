"""P1-14: blurred / faint scans are flagged with a draft request for a legible copy."""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFilter

from app.main import app
from app.services import ocr_service
from app.services.ai_scrutiny_service import AiScrutinyService
from app.services.pdf_service import PdfService
from tests.phase0_helpers import make_text_pdf, new_case

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_real_ocr(monkeypatch):
    """These tests are about the scan rating, not OCR: keep Tesseract out (it is slow on full pages)."""
    monkeypatch.setattr(ocr_service, "tessdata_dir", lambda: "/fake")
    monkeypatch.setattr(ocr_service, "tesseract_page", lambda _p: "machine-read text")


def scan_png(blur: float = 0.0, blank: bool = False) -> bytes:
    """A synthetic 'scanned' page of text lines (no text layer), optionally blurred."""
    img = Image.new("L", (1240, 1754), 255)
    if not blank:
        d = ImageDraw.Draw(img)
        for i in range(40):
            d.text((80, 80 + i * 40), f"SALE DEED  Survey No. 142/3A  Velachery village  line {i}  " * 2, fill=0)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def quality(png: bytes):
    _, pages, _ = PdfService.extract_pages_and_metadata(png)
    return pages[0]["scan_quality"]


def test_sharp_scan_is_good():
    assert quality(scan_png()) == ocr_service.QUALITY_GOOD


def test_blurred_scan_is_poor():
    assert quality(scan_png(blur=2.5)) == ocr_service.QUALITY_POOR


def test_blank_page_is_blank_not_poor():
    assert quality(scan_png(blank=True)) == ocr_service.QUALITY_BLANK


def test_text_layer_pages_are_not_rated():
    _, pages, _ = PdfService.extract_pages_and_metadata(make_text_pdf(
        "This deed of absolute sale is executed at Chennai between the vendor and the purchaser.",
        "Schedule: all that piece of land in Survey No. 142/3A, Velachery village."))
    assert pages[0]["scan_quality"] is None


def _doc(pages):
    return {"id": "d1", "file_name": "EC.pdf", "doc_type": "Encumbrance Certificate (EC)", "doc_date": None, "pages": pages}


def test_poor_pages_produce_one_finding_with_a_draft_request():
    doc = _doc([{"page_number": 1, "raw_text": "ok", "ocr_engine": "tesseract", "scan_quality": "good"},
                {"page_number": 2, "raw_text": "...", "ocr_engine": "tesseract", "scan_quality": "poor"},
                {"page_number": 3, "raw_text": "", "ocr_engine": "none", "scan_quality": "good"},
                {"page_number": 4, "raw_text": "", "ocr_engine": "none", "scan_quality": "blank"}])
    found = [f for f in AiScrutinyService._code_checks([doc]) if f["title"].startswith("Not Clearly Legible")]
    assert len(found) == 1
    f = found[0]
    assert "pages 2, 3" in f["title"], "a blank page is not reported; an inked page that yielded no text is"
    assert f["source_doc_id"] == "d1" and f["page_number"] == 2
    assert "legible copy" in f["suggested_query_text"]
    assert "verified" not in (f["description"] + f["title"]).lower()


def test_clean_documents_produce_no_legibility_finding():
    doc = _doc([{"page_number": 1, "raw_text": "ok", "ocr_engine": "text_layer", "scan_quality": None}])
    assert not [f for f in AiScrutinyService._code_checks([doc]) if f["title"].startswith("Not Clearly Legible")]


def test_api_reports_hard_to_read_pages_and_scrutiny_flags_them():
    case_id = new_case(client)
    up = client.post(f"/api/v1/cases/{case_id}/documents/upload",
                     files={"file": ("ec_scan.png", scan_png(blur=2.5), "image/png")},
                     data={"doc_type": "Encumbrance Certificate (EC)"}).json()
    doc = next(d for d in client.get(f"/api/v1/cases/{case_id}/documents").json() if d["id"] == up["id"])
    assert doc["hardToReadPages"] == [1]
    assert client.get(f"/api/v1/documents/{up['id']}/pages").json()[0]["scanQuality"] == "poor"
    titles = [f["title"] for f in client.post(f"/api/v1/cases/{case_id}/scrutiny/analyze").json()]
    assert any(t.startswith("Not Clearly Legible: ec_scan.png") for t in titles)
