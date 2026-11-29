"""P1-18: title checks found by reviewing a real Chennai UDS sale deed (fictional text here, no client data)."""
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.ai_scrutiny_service import AiScrutinyService
from app.services.title_checks import own_document_numbers
from app.services.value_extraction import extract_from_pages
from tests.phase0_helpers import new_case

client = TestClient(app)

SEAL = "DOCUMENT No./YEAR 4321/2014 Page No. {n} Total Page 12"
PAGES = [
    "SALE DEED. This Deed of Sale Executed at Chennai on this 23rd Day of March 2014. Mrs. A. Sample, represented "
    "by her Power agent Mr. B. Agent (General Power of Attorney dated 05.03.2014, registered as Document No.4711/2014, "
    "on the file of SRO, Saidapet) herein after called as VENDOR.",
    "Comprised in Survey No.77/3 measuring 4.59 Cents or 2000 Sq.Ft, purchased from Mr. C. Owner represented by "
    "their Power agent Mr. D. Agent by a Sale Deed dated 11.07.1986 registered as Document No. 2950/1986 "
    "(Book 1, Volume No.12) on the file of SRO. Saidapet.",
    "she intends to sell the Schedule B Property i.e 300 Sq.Ft undivided Share of Land out of Plot No.4 for a sale "
    "consideration of Rs.12,00,000/-. Rs.4,00,000/- paid by the PURCHASER towards Advance in Cash On 10.03.2014.",
    "B SCHEDULE: 300 Sq.ft Undivided Share of Land out of A Schedule Property.",
]


def deed(doc_type="Sale Deed / Title Deed"):
    return {"id": "d1", "file_name": "sale_deed.pdf", "doc_type": doc_type, "doc_date": None,
            "pages": [{"page_number": i + 1, "raw_text": t + "\n" + SEAL.format(n=i + 1), "ocr_engine": "tesseract"}
                      for i, t in enumerate(PAGES)]}


def code_checks(docs):
    return AiScrutinyService._code_checks(docs)


def titles(findings):
    return [f["title"] for f in findings]


def test_the_deeds_own_number_is_not_reported_as_cited():
    assert "4321/2014" in own_document_numbers(deed())
    assert not any("4321/2014" in t for t in titles(code_checks([deed()])))


def test_cited_parent_sale_deed_is_flagged_with_a_query():
    f = next(f for f in code_checks([deed()]) if f["title"] == "Cited Sale Deed Not Furnished: Doc. No. 2950/1986")
    assert f["severity"] == "critical" and f["category"] == "Missing Mandatory Document"
    assert f["page_number"] == 2 and "2950/1986" in f["evidence_snippet"]
    assert "certified copy of the Sale Deed registered as Document No. 2950/1986 on the file of SRO Saidapet" in f["suggested_query_text"]


def test_power_of_attorney_sale_lists_what_to_verify():
    f = next(f for f in code_checks([deed()]) if f["title"].startswith("Executed Through a Power Agent"))
    assert "4711/2014" in f["description"] and "4711/2014" in f["suggested_query_text"]
    assert "principal alive" in f["description"]
    assert not any(t.startswith("Cited") and "4711/2014" in t for t in titles(code_checks([deed()]))), \
        "the power of attorney is reported once, with what to verify"


def test_power_of_attorney_furnished_is_an_observation_not_a_missing_document():
    poa = {"id": "d2", "file_name": "gpa.pdf", "doc_type": "Power of Attorney", "doc_date": None,
           "pages": [{"page_number": 1, "raw_text": "General Power of Attorney"}]}
    f = next(f for f in code_checks([deed(), poa]) if f["title"].startswith("Executed Through a Power Agent"))
    assert f["category"] == "Other Observation"


def test_cash_consideration_through_an_agent_is_a_warning():
    f = next(f for f in code_checks([deed()]) if f["title"] == "Consideration Recorded as Paid in Cash")
    assert f["severity"] == "warning" and "receive the consideration" in f["description"]


def test_uds_sale_asks_for_the_flat_documents():
    f = next(f for f in code_checks([deed()]) if f["title"].startswith("Flat Purchase (Undivided Share of Land)"))
    q = f["suggested_query_text"]
    assert "construction agreement" in q and "approved building plan" in q and "completion certificate" in q
    assert "Survey No. 77/3" in q


def test_revenue_records_missing_names_the_survey_number():
    f = next(f for f in code_checks([deed()]) if f["title"].startswith("Revenue Records Not Furnished"))
    assert "Survey No. 77/3" in f["suggested_query_text"]
    patta = {"id": "d3", "file_name": "patta.pdf", "doc_type": "Patta / Chitta", "doc_date": None,
             "pages": [{"page_number": 1, "raw_text": "பட்டா"}]}
    assert not any(t.startswith("Revenue Records") for t in titles(code_checks([deed(), patta])))


def test_deed_style_dates_are_read():
    values = {(v["kind"], v["value"]) for v in extract_from_pages(deed()["pages"])}
    assert ("date", "23rd Day of March 2014") in values
    assert ("date", "11.07.1986") in values


def test_these_checks_also_run_when_the_ai_answers():
    import json
    from unittest.mock import MagicMock
    response = MagicMock()
    response.text = json.dumps({"findings": []})
    gemini = MagicMock()
    gemini.models.generate_content.return_value = response
    with patch("google.genai.Client", return_value=gemini), patch.object(settings, "GEMINI_API_KEY", "test-key"):
        found = titles(AiScrutinyService.analyze_case_documents({"boundary_east": ""}, [deed()]))
    assert "Cited Sale Deed Not Furnished: Doc. No. 2950/1986" in found


def test_accepting_a_finding_drafts_one_bank_query():
    case_id = new_case(client)
    f = client.post(f"/api/v1/cases/{case_id}/scrutiny/findings", json={
        "title": "EC not furnished", "category": "Missing Mandatory Document", "severity": "critical",
        "description": "No EC.", "suggestedQueryText": "Please furnish the EC for 30 years.", "lawyerDecision": "pending",
    }).json()
    client.patch(f"/api/v1/scrutiny/findings/{f["id"]}", json={"decision": "accepted"})
    client.patch(f"/api/v1/scrutiny/findings/{f["id"]}", json={"decision": "accepted"})
    queries = client.get(f"/api/v1/cases/{case_id}/queries").json()
    linked = [q for q in queries if q.get("linkedFindingId") == f["id"]]
    assert len(linked) == 1
    q = linked[0]
    assert q["status"] == "Draft" and q["draftText"] == "Please furnish the EC for 30 years."
    assert not q.get("lawyerApprovedText"), "only the advocate approves the wording (ADR-0002)"


def test_query_codes_are_not_reused_after_a_delete():
    case_id = new_case(client)
    a = client.post(f"/api/v1/cases/{case_id}/queries", json={"title": "A", "draftText": "a"}).json()
    b = client.post(f"/api/v1/cases/{case_id}/queries", json={"title": "B", "draftText": "b"}).json()
    client.delete(f"/api/v1/queries/{a['id']}")
    c = client.post(f"/api/v1/cases/{case_id}/queries", json={"title": "C", "draftText": "c"}).json()
    assert c["queryCode"] not in (a["queryCode"], b["queryCode"])
    from datetime import datetime, timezone
    assert c["queryCode"].startswith(f"REQ-{datetime.now(timezone.utc).year}-")


# ---------------------------------------------------------------- regressions from the real file

def test_no_charge_covenant_is_not_flagged_as_a_charge():
    doc = {"id": "d1", "file_name": "deed.pdf", "doc_type": "Sale Deed / Title Deed", "doc_date": None, "pages": [{
        "page_number": 1, "ocr_engine": "tesseract",
        "raw_text": "b. That the property is free from all encumbrance, attachments,\ncourt or acquisition proceedings or "
                    "charges of any kind and the VENDOR continue to be in possession. 4. The said property is not "
                    "subject to any subsisting mortgage legal or equitable charge, attachment or lien."}]}
    with patch.object(settings, "GEMINI_API_KEY", ""):
        found = titles(AiScrutinyService.analyze_case_documents({}, [doc]))
    assert "Encumbrance or Charge Reference in Deed Recital" not in found


def test_a_real_charge_is_still_flagged():
    doc = {"id": "d1", "file_name": "deed.pdf", "doc_type": "Sale Deed / Title Deed", "doc_date": None, "pages": [{
        "page_number": 1, "ocr_engine": "tesseract",
        "raw_text": "The property was mortgaged to Indian Bank by a deed of simple mortgage dated 01.02.2010 for a loan."}]}
    with patch.object(settings, "GEMINI_API_KEY", ""):
        assert "Encumbrance or Charge Reference in Deed Recital" in titles(AiScrutinyService.analyze_case_documents({}, [doc]))


def test_a_cited_power_of_attorney_number_is_not_the_deeds_own_number():
    from app.services.pdf_service import PdfService
    text = ("\n--- PAGE 1 ---\nSALE DEED This Deed of Sale Executed at Chennai on this 23rd Day of March 2014"
            "\n--- PAGE 2 ---\n(General Power of Attorney dated 05.03.2014, registered as Document No.4711/2014, "
            "on the file of SRO, Saidapet) herein after called as VENDOR"
            "\n--- PAGE 3 ---\nby a Sale Deed dated 11.07.1986 registered as Document No. 2950/1986")
    meta = PdfService._extract_legal_metadata(text)
    assert meta["registration_number"] is None, "a wrong number is worse than none"
    assert meta["doc_date"] == "23rd Day of March 2014", "the execution date, not a recited parent deed's date"
    assert meta["sub_registrar_office"] == "Saidapet"


# ---------------------------------------------------------------- Tamil deeds (P1-22)

TAMIL_DEED = {
    "id": "t1", "file_name": "kiraya_sasanam.pdf", "doc_type": "Sale Deed / Title Deed", "doc_date": None,
    "pages": [
        {"page_number": 1, "raw_text": "மேற்படி சொத்து எழுதிக் கொடுப்பவருக்கு 15.04.1996 ஆம் தேதி தாம்பரம் சார்பதிவாளர் "
                                       "அலுவலகத்தில் ஆவண எண் 2861/1996 ஆக பதிவு செய்யப்பட்ட கிரைய பத்திரத்தின் மூலம் கிடைக்கப்பெற்றது."},
        {"page_number": 2, "raw_text": "மேற்படி சொத்து எவ்வித அடமானமும் வில்லங்கமும் இல்லாதது என்று உறுதி கூறுகிறேன். "
                                       "புல எண் 212/4 இல் மனை எண் 18."},
    ],
}


def test_tamil_cited_deed_is_flagged_with_its_kind_and_office():
    f = next(f for f in code_checks([TAMIL_DEED]) if "2861/1996" in f["title"])
    assert f["title"] == "Cited Sale Deed Not Furnished: Doc. No. 2861/1996", "Tamil names the deed kind after the number"
    assert f["severity"] == "critical"
    assert "on the file of SRO தாம்பரம்" in f["suggested_query_text"]


def test_tamil_no_mortgage_covenant_is_not_a_charge():
    with patch.object(settings, "GEMINI_API_KEY", ""):
        findings = AiScrutinyService.analyze_case_documents({"boundary_east": ""}, [TAMIL_DEED])
    assert not any(f["category"] == "Encumbrance / Charge" and f["severity"] == "critical" for f in findings)


def test_tamil_mortgage_not_released_is_still_flagged():
    doc = dict(TAMIL_DEED, pages=[{"page_number": 1, "raw_text": "மேற்படி சொத்து கூட்டுறவு வங்கியில் அடமானம் "
                                   "வைக்கப்பட்டுள்ளது, அது இன்னும் விடுவிக்கப்படவில்லை."}])
    with patch.object(settings, "GEMINI_API_KEY", ""):
        findings = AiScrutinyService.analyze_case_documents({"boundary_east": ""}, [doc])
    assert any(f["title"] == "Encumbrance or Charge Reference in Deed Recital" for f in findings)
