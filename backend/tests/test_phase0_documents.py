"""P0-10: no invented document values (ADR-0001)."""
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.services import pdf_service as pdf_module
from app.services.pdf_service import PdfService
from tests.phase0_helpers import make_text_pdf, new_case

client = TestClient(app)


def _upload(case_id: str, pdf: bytes, name: str = "deed.pdf"):
    res = client.post(f"/api/v1/cases/{case_id}/documents/upload",
                      files={"file": (name, pdf, "application/pdf")}, data={"doc_type": "Sale Deed / Title Deed"})
    assert res.status_code == 201, res.text
    return res.json()


# acceptance 1
def test_text_layer_pdf_has_full_confidence():
    doc = _upload(new_case(client), make_text_pdf(
        "This deed of absolute sale is executed at Chennai between the vendor and the purchaser.",
        "Schedule: all that piece of land in Survey No. 142/3A, Velachery village."))
    assert doc["confidenceScore"] == 1.0
    assert doc["status"] == "Review Ready"


# acceptance 2
def test_missing_date_is_reported_not_replaced_by_today():
    doc = _upload(new_case(client), make_text_pdf(
        "This deed of absolute sale is executed between the vendor and the purchaser.",
        "Schedule: all that piece of land in Survey No. 142/3A, Velachery village."))
    assert doc["docDate"] == "Not detected"


# acceptance 3
def test_extraction_failure_is_marked_failed_with_zero_confidence():
    case_id = new_case(client)
    with patch.object(pdf_module.pdf_service, "extract_pages_and_metadata", side_effect=RuntimeError("boom")):
        uploaded = _upload(case_id, make_text_pdf("anything"))
    # A page without a text layer is read in the background (P1-04); the result is on the document.
    doc = next(d for d in client.get(f"/api/v1/cases/{case_id}/documents").json() if d["id"] == uploaded["id"])
    assert doc["status"] == "Failed"
    assert doc["confidenceScore"] == 0.0
    assert doc["pageCount"] == 0
    assert doc["sampleSnippets"] == []


def test_ocr_page_has_no_invented_confidence():
    # Superseded in P1-04: OCR engine scores are not shown as confidence (R-36, ADR-0004).
    from app.services import ocr_service
    with patch.object(ocr_service, "tessdata_dir", return_value=None), \
         patch.object(ocr_service, "rapidocr_page", return_value="SALE DEED REGISTERED AT SRO VELACHERY"):
        _, pages, _ = PdfService.extract_pages_and_metadata(make_text_pdf())
    assert pages[0]["ocr_applied"] is True
    assert pages[0]["ocr_engine"] == "rapidocr"
    assert pages[0]["confidence"] is None


def test_unreadable_bytes_are_not_reported_as_ocr_processed():
    _, pages, _ = PdfService.extract_pages_and_metadata(b"this is neither a pdf nor an image")
    assert pages[0]["ocr_applied"] is False
    assert pages[0]["confidence"] == 0.0


def test_corrupt_image_upload_is_marked_failed():
    doc_res = client.post(f"/api/v1/cases/{new_case(client)}/documents/upload",
                          files={"file": ("scan.png", b"\x89PNG\r\n\x1a\n truncated", "image/png")})
    assert doc_res.status_code == 201
    assert doc_res.json()["status"] == "Failed"
    assert doc_res.json()["confidenceScore"] == 0.0
