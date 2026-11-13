"""P1-16: machine-read values the advocate confirms against the page (ADR-0004)."""
from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.services.value_extraction import extract_from_pages
from tests.phase0_helpers import make_text_pdf, new_case

client = TestClient(app)

DEED = make_text_pdf(
    "This sale deed, Document No. 1234/2019, is executed at Chennai on 15-03-2019.",
    "Schedule: Survey No. 123/4A, Velachery village, extent 2400 sq.ft. Patta No. 789.")


def kinds(values):
    return {(v["kind"], v["value"]) for v in values}


def test_extracts_english_and_tamil_values():
    found = extract_from_pages([
        {"page_number": 1, "ocr_engine": "text_layer", "raw_text": "Document No. 1234/2019 dated 15-03-2019. Survey No. 142/3A, extent 2.5 acres."},
        {"page_number": 2, "ocr_engine": "tesseract", "raw_text": "புல எண் 12/3 விஸ்தீரணம் 4 ஏக்கர் 50 சென்ட். பட்டா எண் : 1234. 01-Jan-2015 (முதல்)"},
    ])
    assert {("document_number", "1234/2019"), ("date", "15-03-2019"), ("survey_number", "142/3A"), ("extent", "2.5 acres"),
            ("survey_number", "12/3"), ("extent", "4 ஏக்கர்"), ("extent", "50 சென்ட்"), ("patta_number", "1234"),
            ("date", "01-Jan-2015")} <= kinds(found)


def test_survey_number_stops_before_a_hyphenated_extent():
    found = extract_from_pages([{"page_number": 1, "ocr_engine": "tesseract", "raw_text": "புல எண் 2/3 - 9 ஏர்ஸ்"}])
    assert ("survey_number", "2/3") in kinds(found)


def test_cloud_reading_is_cross_checked_against_tesseract():
    # The invented "180 சென்ட்" and the misread "2/8" from the Gemini test (R-39).
    found = {v["value"]: v["crosscheck"] for v in extract_from_pages([{
        "page_number": 1, "ocr_engine": "gemini", "crosscheck_text": "புல எண் 2/3 - 9 ஏர்ஸ் 01-Jan-2015",
        "raw_text": "புல எண் 2/8 - 9 ஏர்ஸ். 01-Jan-2015. சொத்தின் விஸ்தீரணம்: 180 சென்ட்"}])}
    assert found["2/8"] == "disagrees"
    assert found["180 சென்ட்"] == "disagrees"
    assert found["01-Jan-2015"] == "agrees"


def test_engine_labels():
    assert extract_from_pages([{"page_number": 1, "ocr_engine": "text_layer", "raw_text": "Patta No. 5"}])[0]["crosscheck"] == "exact"
    assert extract_from_pages([{"page_number": 1, "ocr_engine": "tesseract", "raw_text": "Patta No. 5"}])[0]["crosscheck"] == "single_engine"


def _upload(case_id):
    res = client.post(f"/api/v1/cases/{case_id}/documents/upload", files={"file": ("deed.pdf", DEED, "application/pdf")})
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_upload_extracts_values_unconfirmed():
    case_id = new_case(client)
    _upload(case_id)
    values = client.get(f"/api/v1/cases/{case_id}/values").json()
    assert {("document_number", "1234/2019"), ("survey_number", "123/4A"), ("patta_number", "789"),
            ("extent", "2400 sq.ft")} <= kinds(values)
    assert all(v["status"] == "unconfirmed" and v["crosscheck"] == "exact" for v in values)
    assert values[0]["documentName"] == "deed.pdf"


def test_confirm_correct_and_reset():
    case_id = new_case(client)
    _upload(case_id)
    v = next(x for x in client.get(f"/api/v1/cases/{case_id}/values").json() if x["kind"] == "survey_number")
    assert client.patch(f"/api/v1/values/{v['id']}", json={"action": "confirm"}).json()["status"] == "confirmed"
    corrected = client.patch(f"/api/v1/values/{v['id']}", json={"action": "correct", "correctedValue": "123/4B"}).json()
    assert corrected["status"] == "corrected" and corrected["correctedValue"] == "123/4B"
    assert client.patch(f"/api/v1/values/{v['id']}", json={"action": "correct", "correctedValue": " "}).status_code == 400
    assert client.patch(f"/api/v1/values/{v['id']}", json={"action": "reset"}).json()["status"] == "unconfirmed"


def test_refresh_keeps_reviewed_values_and_does_not_duplicate():
    case_id = new_case(client)
    _upload(case_id)
    before = client.get(f"/api/v1/cases/{case_id}/values").json()
    v = next(x for x in before if x["kind"] == "patta_number")
    client.patch(f"/api/v1/values/{v['id']}", json={"action": "confirm"})
    after = client.post(f"/api/v1/cases/{case_id}/values/refresh").json()
    assert len(after) == len(before)
    assert next(x for x in after if x["kind"] == "patta_number")["status"] == "confirmed"


def test_page_image_highlights_a_text_layer_value():
    case_id = new_case(client)
    doc_id = _upload(case_id)
    res = client.get(f"/api/v1/documents/{doc_id}/pages/1/image", params={"highlight": "123/4A"})
    assert res.status_code == 200 and res.headers["content-type"] == "image/png"
    assert res.headers["X-Value-Located"] == "yes"
    assert client.get(f"/api/v1/documents/{doc_id}/pages/9/image").status_code == 404


def test_values_are_deleted_with_their_document():
    case_id = new_case(client)
    doc_id = _upload(case_id)
    assert client.get(f"/api/v1/cases/{case_id}/values").json()
    client.delete(f"/api/v1/documents/{doc_id}")
    assert client.get(f"/api/v1/cases/{case_id}/values").json() == []


def test_another_advocate_cannot_see_or_review_values():
    case_id = new_case(client)
    doc_id = _upload(case_id)
    v = client.get(f"/api/v1/cases/{case_id}/values").json()[0]
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(user_id="someone-else", tenant_id="t")
    try:
        assert client.get(f"/api/v1/cases/{case_id}/values").status_code == 404
        assert client.patch(f"/api/v1/values/{v['id']}", json={"action": "confirm"}).status_code == 404
        assert client.get(f"/api/v1/documents/{doc_id}/pages/1/image").status_code == 404
    finally:
        app.dependency_overrides.pop(get_current_user, None)


# ---------------------------------------------------------------- P1-17: highlighting on scanned pages

def test_locate_in_words_finds_the_shortest_run():
    from app.services.value_extraction import locate_in_words
    words = [[10, 10, 50, 20, "Survey"], [55, 10, 70, 20, "No."], [75, 10, 120, 20, "142/3A,"],
             [10, 30, 40, 40, "2400"], [45, 30, 80, 40, "sq.ft"]]
    assert locate_in_words(words, "142/3A") == [75, 10, 120, 20]
    assert locate_in_words(words, "2400 sq.ft") == [10, 30, 80, 40]
    assert locate_in_words(words, "999") is None
    assert locate_in_words(None, "142/3A") is None


def test_scanned_image_value_is_highlighted_from_ocr_word_positions(monkeypatch):
    """A JPEG/PNG upload (opens as an image, not a PDF) read by OCR: the value is outlined."""
    import io
    from PIL import Image
    from app.services import ocr_service

    def fake_tesseract(_page):
        text = ocr_service.OcrText("Search Period: 22-Jan-2014 - 07-Jan-2026")
        text.words = [[10, 10, 90, 22, "Search"], [95, 10, 150, 22, "Period:"], [155, 10, 230, 22, "22-Jan-2014"],
                      [235, 10, 240, 22, "-"], [245, 10, 320, 22, "07-Jan-2026"]]
        return text

    monkeypatch.setattr(ocr_service, "tessdata_dir", lambda: "/fake")
    monkeypatch.setattr(ocr_service, "tesseract_page", fake_tesseract)
    buf = io.BytesIO()
    Image.new("L", (600, 400), 255).save(buf, "PNG")
    case_id = new_case(client)
    doc_id = client.post(f"/api/v1/cases/{case_id}/documents/upload",
                         files={"file": ("ec.png", buf.getvalue(), "image/png")},
                         data={"doc_type": "Encumbrance Certificate (EC)"}).json()["id"]
    values = client.get(f"/api/v1/cases/{case_id}/values").json()
    assert ("date", "22-Jan-2014") in kinds(values)
    res = client.get(f"/api/v1/documents/{doc_id}/pages/1/image", params={"highlight": "22-Jan-2014"})
    assert res.status_code == 200, res.text
    assert res.headers["X-Value-Located"] == "yes"
    assert client.get(f"/api/v1/documents/{doc_id}/pages/1/image", params={"highlight": "31-12-1999"}).headers["X-Value-Located"] == "no"
