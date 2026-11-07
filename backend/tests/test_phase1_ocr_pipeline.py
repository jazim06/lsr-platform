"""P1-04: Tamil-aware text-layer check, OCR engine choice, background reading, honest provenance."""
import os
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz

from app.api.v1.documents import READING_STATUS, mark_interrupted_reads
from app.db.models import DocumentModel
from app.db.session import SessionLocal
from app.main import app
from app.services import ocr_service
from app.services.pdf_service import PdfService, has_usable_text_layer, text_layer_is_garbled
from tests.phase0_helpers import make_text_pdf, new_case

client = TestClient(app)

TAMIL_LINE = ("தமிழ்நாடு அரசு வருவாய் மற்றும் பேரிடர் மேலாண்மைத் துறை. "
              "மாவட்டம் : சென்னை. வட்டம் : மதுரவாயல். பட்டா எண் 1234.")
# Text layer of a correctly displayed Tamil PDF whose fonts map glyphs to the wrong characters.
GARBLED_TAMIL = "தȟǛநாȅ அரǹ வȩவாɗ மǤȮǜ ப\nேȧடǣ ம\nேலாǟ\nம\nைǧ ȏ\nற\nை. மாவɕடǜ :\nச\nெǠ\nன\nை"
TAMIL_FONTS = ["/System/Library/Fonts/Supplemental/Tamil Sangam MN.ttc",
               "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf",
               "/usr/share/fonts/opentype/noto/NotoSansTamil-Regular.ttf"]


def tamil_font():
    return next((f for f in TAMIL_FONTS if os.path.exists(f)), None)


def tamil_pdf(text: str) -> bytes:
    """A PDF with shaped Tamil text (HarfBuzz via insert_htmlbox)."""
    font = tamil_font()
    doc = fitz.open()
    page = doc.new_page()
    css = f"@font-face {{font-family: ta; src: url('{os.path.basename(font)}');}} * {{font-family: ta; font-size: 16px;}}"
    page.insert_htmlbox(fitz.Rect(50, 50, 545, 400), f"<p>{text}</p>", css=css, archive=fitz.Archive(os.path.dirname(font)))
    return doc.tobytes()


def flat(text: str) -> str:
    return "".join((text or "").split())


@pytest.fixture
def engines(monkeypatch):
    """Fake OCR engines. Returns a dict to set availability and record calls."""
    state = {"tessdata": "/fake/tessdata", "cloud": None, "gemini_fails": False, "calls": []}

    def tesseract_page(_page):
        state["calls"].append("tesseract")
        return "மாவட்டம் : சென்னை (tesseract)"

    def gemini_page(_page):
        state["calls"].append("gemini")
        if state["gemini_fails"]:
            raise RuntimeError("503 overloaded")
        return "மாவட்டம் : சென்னை (gemini)"

    def rapidocr_page(_page):
        state["calls"].append("rapidocr")
        return "SALE DEED (rapidocr)"

    monkeypatch.setattr(ocr_service, "tessdata_dir", lambda: state["tessdata"])
    monkeypatch.setattr(ocr_service, "cloud_engine", lambda: state["cloud"])
    monkeypatch.setattr(ocr_service, "tesseract_page", tesseract_page)
    monkeypatch.setattr(ocr_service, "gemini_page", gemini_page)
    monkeypatch.setattr(ocr_service, "rapidocr_page", rapidocr_page)
    return state


def read_scan(state):
    """Reads a page that has no text layer."""
    _, pages, _ = PdfService.extract_pages_and_metadata(make_text_pdf())
    return pages[0]


# ---------------------------------------------------------------- text-layer check (R-02)

def test_tamil_text_counts_as_a_text_layer():
    assert has_usable_text_layer(TAMIL_LINE)


def test_garbled_tamil_text_layer_is_not_kept():
    assert text_layer_is_garbled(GARBLED_TAMIL)
    assert not has_usable_text_layer(GARBLED_TAMIL)


def test_english_and_bilingual_text_layers_are_kept():
    assert has_usable_text_layer("This deed of absolute sale is executed at Chennai between the vendor and purchaser.")
    assert has_usable_text_layer("Survey No. 142/3A புல எண் Velachery village கிராமம் Chennai District மாவட்டம்.")


def test_good_text_layer_is_never_replaced_by_ocr(engines):
    _, pages, _ = PdfService.extract_pages_and_metadata(make_text_pdf(
        "This deed of absolute sale is executed at Chennai between the vendor and the purchaser.",
        "Schedule: all that piece of land in Survey No. 142/3A, Velachery village."))
    assert pages[0]["ocr_engine"] == ocr_service.TEXT_LAYER
    assert pages[0]["confidence"] == 1.0
    assert engines["calls"] == []


@pytest.mark.skipif(tamil_font() is None, reason="no Tamil font on this machine")
def test_tamil_pdf_yields_real_tamil_text():
    """R-02 regression: whether the text layer is clean (kept) or garbled (OCR'd), the result is Tamil."""
    if ocr_service.tessdata_dir() is None:
        pytest.skip("Tesseract tam/eng models not installed (python -m app.tools.fetch_tessdata)")
    _, pages, _ = PdfService.extract_pages_and_metadata(tamil_pdf(TAMIL_LINE))
    text = flat(pages[0]["raw_text"])
    for word in ("மாவட்டம்", "சென்னை", "மதுரவாயல்"):
        assert word in text, (pages[0]["ocr_engine"], pages[0]["raw_text"][:200])


@pytest.mark.skipif(tamil_font() is None, reason="no Tamil font on this machine")
def test_scanned_tamil_image_is_read_by_tesseract():
    if ocr_service.tessdata_dir() is None:
        pytest.skip("Tesseract tam/eng models not installed (python -m app.tools.fetch_tessdata)")
    png = fitz.open(stream=tamil_pdf(TAMIL_LINE), filetype="pdf")[0].get_pixmap(dpi=150).tobytes("png")
    _, pages, _ = PdfService.extract_pages_and_metadata(png)
    assert pages[0]["ocr_engine"] == ocr_service.TESSERACT
    assert pages[0]["confidence"] is None, "no OCR confidence is shown until it is measured (R-36)"
    assert "சென்னை" in flat(pages[0]["raw_text"])


# ---------------------------------------------------------------- engine choice

def test_scan_is_read_by_tesseract_by_default(engines):
    page = read_scan(engines)
    assert page["ocr_engine"] == ocr_service.TESSERACT
    assert page["crosscheck_text"] is None
    assert page["confidence"] is None
    assert engines["calls"] == ["tesseract"]


def test_cloud_engine_reads_and_tesseract_is_kept_for_the_cross_check(engines):
    engines["cloud"] = ocr_service.GEMINI
    page = read_scan(engines)
    assert page["ocr_engine"] == ocr_service.GEMINI
    assert "(gemini)" in page["raw_text"]
    assert "(tesseract)" in page["crosscheck_text"]


def test_cloud_failure_falls_back_to_tesseract(engines):
    engines["cloud"] = ocr_service.GEMINI
    engines["gemini_fails"] = True
    page = read_scan(engines)
    assert page["ocr_engine"] == ocr_service.TESSERACT
    assert "(tesseract)" in page["raw_text"]


def test_without_tamil_models_rapidocr_is_labelled(engines):
    engines["tessdata"] = None
    page = read_scan(engines)
    assert page["ocr_engine"] == ocr_service.RAPIDOCR
    assert page["confidence"] is None


def test_nothing_readable_is_reported_not_invented(engines, monkeypatch):
    engines["tessdata"] = None
    monkeypatch.setattr(ocr_service, "rapidocr_page", lambda _p: "")
    page = read_scan(engines)
    assert page["ocr_engine"] == ocr_service.NOT_READ
    assert page["confidence"] == 0.0
    assert "no text could be read" in page["raw_text"]


def test_cloud_ocr_is_off_by_default():
    from app.core.config import Settings
    assert Settings(_env_file=None).OCR_CLOUD_ENGINE == ""


# ---------------------------------------------------------------- API: background reading and provenance

def _upload(case_id, data, name="scan.pdf"):
    res = client.post(f"/api/v1/cases/{case_id}/documents/upload",
                      files={"file": (name, data, "application/pdf")}, data={"doc_type": "Patta / Chitta"})
    assert res.status_code == 201, res.text
    return res.json()


def _doc(case_id, doc_id):
    return next(d for d in client.get(f"/api/v1/cases/{case_id}/documents").json() if d["id"] == doc_id)


def test_scanned_upload_is_read_in_the_background(engines):
    case_id = new_case(client)
    uploaded = _upload(case_id, make_text_pdf())
    assert uploaded["status"] == READING_STATUS
    assert uploaded["readMethod"] == "pending"
    # TestClient runs background tasks before returning, so reading has finished here.
    doc = _doc(case_id, uploaded["id"])
    assert doc["status"] == "Review Ready"
    assert doc["readMethod"] == "tesseract"
    pages = client.get(f"/api/v1/documents/{uploaded['id']}/pages").json()
    assert pages[0]["ocrEngine"] == "tesseract"


def test_digital_pdf_is_read_immediately(engines):
    doc = _upload(new_case(client), make_text_pdf(
        "This deed of absolute sale is executed at Chennai between the vendor and the purchaser.",
        "Schedule: all that piece of land in Survey No. 142/3A, Velachery village."), name="deed.pdf")
    assert doc["status"] == "Review Ready"
    assert doc["readMethod"] == "text_layer"
    assert engines["calls"] == []


def test_cloud_read_document_exposes_the_cross_check(engines):
    engines["cloud"] = ocr_service.GEMINI
    case_id = new_case(client)
    uploaded = _upload(case_id, make_text_pdf())
    assert _doc(case_id, uploaded["id"])["readMethod"] == "gemini"
    page = client.get(f"/api/v1/documents/{uploaded['id']}/pages").json()[0]
    assert page["ocrEngine"] == "gemini"
    assert "(tesseract)" in page["crosscheckText"]


def _set_status(doc_id, status, uploaded_at=None):
    db = SessionLocal()
    try:
        doc = db.query(DocumentModel).filter(DocumentModel.id == doc_id).first()
        doc.processing_status = status
        if uploaded_at:
            doc.uploaded_at = uploaded_at
        db.commit()
    finally:
        db.close()


def test_scrutiny_waits_while_documents_are_being_read(engines):
    case_id = new_case(client)
    uploaded = _upload(case_id, make_text_pdf())
    _set_status(uploaded["id"], READING_STATUS)
    res = client.post(f"/api/v1/cases/{case_id}/scrutiny/analyze")
    assert res.status_code == 409
    assert "still being read" in res.json()["detail"]


def test_reads_interrupted_by_a_restart_are_marked_failed(engines):
    case_id = new_case(client)
    old = _upload(case_id, make_text_pdf())
    fresh = _upload(case_id, make_text_pdf())
    _set_status(old["id"], READING_STATUS, datetime.now(timezone.utc) - timedelta(hours=1))
    _set_status(fresh["id"], READING_STATUS)
    assert mark_interrupted_reads() >= 1
    assert _doc(case_id, old["id"])["status"] == "Failed"
    assert _doc(case_id, fresh["id"])["status"] == READING_STATUS


def test_health_reports_ocr_engines():
    body = client.get("/api/v1/health/details").json()
    assert "ocr_tesseract_available" in body
    assert "ocr_cloud_engine" in body
