"""P0-03 (EC period), P0-04 (finding provenance), P0-12 (missing-document findings kept)."""
import json
from datetime import date
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.services.ai_scrutiny_service import AiScrutinyService, find_ec_period
from tests.phase0_helpers import make_text_pdf, new_case

client = TestClient(app)

SALE = {
    "id": "d-sale", "file_name": "sale_deed.pdf", "doc_type": "Sale Deed / Title Deed",
    "doc_date": "12th day of March 2015",
    "pages": [{"page_number": 1, "raw_text": "This sale deed is executed at Chennai on 12th day of March 2015."}],
}


def ec_doc(text: str, doc_id: str = "d-ec", name: str = "EC_Form15.pdf") -> dict:
    return {"id": doc_id, "file_name": name, "doc_type": "Encumbrance Certificate (EC)", "doc_date": None,
            "pages": [{"page_number": 1, "raw_text": text}]}


def rule_findings(docs):
    with patch.object(settings, "GEMINI_API_KEY", ""):
        return AiScrutinyService.analyze_case_documents({"boundary_east": ""}, docs)


def ec_findings(findings):
    return [f for f in findings if f["title"].startswith("EC ")]


# ---------------------------------------------------------------- P0-03

def test_short_ec_is_a_warning_with_a_query_for_the_missing_period():
    found = ec_findings(rule_findings([SALE, ec_doc("Encumbrance certificate for the period 01-01-2020 to 31-12-2024")]))
    assert len(found) == 1
    f = found[0]
    assert f["severity"] == "warning"
    assert "5 Years" in f["title"] and "30 Required" in f["title"]
    assert "01-01-2020 to 31-12-2024" in f["evidence_snippet"]
    assert "01-01-1995" in f["suggested_query_text"] and "31-12-2019" in f["suggested_query_text"]
    assert f["source_doc_id"] == "d-ec"


def test_thirty_year_ec_is_info_and_never_says_verified():
    found = ec_findings(rule_findings([SALE, ec_doc("Search period: 01/01/1995 - 31/12/2024")]))
    assert len(found) == 1
    f = found[0]
    assert f["severity"] == "info"
    assert f["title"] == "EC Period Read: 01-01-1995 to 31-12-2024"
    assert "verified" not in f["description"].lower()
    assert f["suggested_query_text"] is None


def test_consecutive_ecs_are_joined():
    docs = [SALE,
            ec_doc("Manual EC for the period 01-01-1995 to 31-12-2009", "d-ec1", "EC_manual.pdf"),
            ec_doc("Online EC for the period 01-01-2010 to 31-12-2024", "d-ec2", "EC_online.pdf")]
    found = ec_findings(rule_findings(docs))
    assert len(found) == 1
    assert found[0]["severity"] == "info"
    assert "01-01-1995 to 31-12-2024" in found[0]["title"]


def test_gap_between_ecs_is_reported():
    docs = [SALE,
            ec_doc("EC for the period 01-01-1990 to 31-12-2000", "d-ec1", "EC_old.pdf"),
            ec_doc("EC for the period 01-01-2015 to 31-12-2024", "d-ec2", "EC_new.pdf")]
    f = ec_findings(rule_findings(docs))[0]
    assert f["severity"] == "warning"
    assert "do not join" in f["description"]


def test_unreadable_ec_period_asks_for_a_manual_check():
    found = ec_findings(rule_findings([SALE, ec_doc("Encumbrance Certificate. Entries are listed below.")]))
    assert len(found) == 1
    assert found[0]["severity"] == "warning"
    assert "Could Not Be Read" in found[0]["title"]


def test_ec_period_formats():
    assert find_ec_period("from 1st January 1995 to 31st December 2024")[:2] == (date(1995, 1, 1), date(2024, 12, 31))
    assert find_ec_period("EC 01-Jan-2000 till 31-Dec-2020")[:2] == (date(2000, 1, 1), date(2020, 12, 31))
    assert find_ec_period("for the years 1996 to 2025")[:2] == (date(1996, 1, 1), date(2025, 12, 31))
    assert find_ec_period("no period here") is None


def test_rule_engine_never_says_verified():
    scenarios = [
        [SALE],
        [SALE, ec_doc("01-01-2020 to 31-12-2024")],
        [SALE, ec_doc("01-01-1990 to 31-12-2024")],
        [SALE, ec_doc("unreadable")],
    ]
    for docs in scenarios:
        for f in rule_findings(docs):
            blob = " ".join(str(f.get(k) or "") for k in ("title", "description", "evidence_snippet", "suggested_query_text"))
            assert "verified" not in blob.lower(), f"rule engine claimed verification: {f['title']}"


# ---------------------------------------------------------------- P0-04

def test_rule_engine_findings_are_labelled():
    for f in rule_findings([SALE]):
        assert f["detection_source"] == "rule_engine"


def _gemini(findings_payload, docs):
    response = MagicMock()
    response.text = json.dumps({"findings": findings_payload})
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = response
    with patch("google.genai.Client", return_value=mock_client), patch.object(settings, "GEMINI_API_KEY", "test-key"):
        return AiScrutinyService.analyze_case_documents({"boundary_east": ""}, docs)


def test_gemini_findings_labelled_unknown_category_mapped_and_unmatched_doc_not_pinned():
    docs = [SALE, ec_doc("01-01-1995 to 31-12-2024")]
    findings = _gemini([{
        "title": "Odd recital",
        "category": "Something The Model Invented",
        "severity": "warning",
        "description": "An unusual clause.",
        "source_doc_name": "Some_Other_File.pdf",
        "page_number": 2,
        "evidence_snippet": "",
    }], docs)
    findings = [f for f in findings if f["detection_source"] == "gemini"]  # code checks also run (P1-12)
    assert len(findings) == 1
    f = findings[0]
    assert f["detection_source"] == "gemini"
    assert f["category"] == "Other Observation"
    assert f["source_doc_id"] is None, "unmatched findings must not be pinned to the first document"


def test_api_persists_detection_source():
    case_id = new_case(client)
    pdf = make_text_pdf("Deed of absolute sale executed on 12th day of March 2015.", "Bounded on East by: Road.")
    up = client.post(f"/api/v1/cases/{case_id}/documents/upload",
                     files={"file": ("sale.pdf", pdf, "application/pdf")}, data={"doc_type": "Sale Deed / Title Deed"})
    assert up.status_code == 201
    with patch.object(settings, "GEMINI_API_KEY", ""):
        res = client.post(f"/api/v1/cases/{case_id}/scrutiny/analyze")
    assert res.status_code == 200
    assert res.json() and all(f["detectionSource"] == "rule_engine" for f in res.json())

    manual = client.post(f"/api/v1/cases/{case_id}/scrutiny/findings", json={
        "title": "Advocate note", "category": "Other Observation", "severity": "info", "description": "Seen.",
    })
    assert manual.status_code == 201
    assert manual.json()["detectionSource"] == "advocate"
    assert manual.json()["evidenceSnippet"] == "", "description must not be shown as evidence"


# ---------------------------------------------------------------- P0-12

def test_missing_patta_finding_is_kept():
    finding = {
        "title": "Patta / Chitta not furnished",
        "category": "Missing Mandatory Document",
        "severity": "warning",
        "description": "Current patta in the name of the vendor has not been produced.",
        "evidence_snippet": "",
    }
    docs = [{"id": "d1", "file_name": "sale_deed.pdf", "pages": [{"page_number": 1, "raw_text": "Sale deed executed at Chennai between the vendor and the purchaser for the schedule property. " * 3}]}]
    assert AiScrutinyService._verify_and_ground_finding(dict(finding), docs) is not None
