"""P0-01 and P0-02: the report states only what the advocate chose and wrote (ADR-0001, ADR-0002)."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.report_service import ReportService, opinion_conclusion, NOT_WRITTEN
from tests.phase0_helpers import pdf_text, new_case

client = TestClient(app)

OUTCOMES = [
    "Opinion Pending",
    "Clear and Marketable Title",
    "Clear with Pre-Disbursement Conditions",
    "Defective Title - Unfit for Mortgage",
    "Awaiting Critical Query Resolution",
]
NOT_CLEAR = {"Opinion Pending", "Defective Title - Unfit for Mortgage", "Awaiting Critical Query Resolution"}

CASE_DATA = {
    "borrower_name": "B", "bank_name": "Indian Bank", "branch": "T. Nagar", "loan_amount": "40L",
    "property_address": "Chennai", "survey_number": "142/3A",
}


def _report(outcome: str, **extra) -> dict:
    data = {"opinionOutcome": outcome, "advocateName": "Adv. Test", "reportRefNumber": "R1",
            "reportDate": "2026-11-06", "isSigned": False}
    data.update(extra)
    return data


# P0-01 acceptance 1
@pytest.mark.parametrize("outcome", OUTCOMES)
def test_pdf_conclusion_follows_selected_opinion(outcome):
    text = pdf_text(ReportService.generate_lsr_pdf_bytes(_report(outcome), CASE_DATA, []))
    assert " ".join(opinion_conclusion(outcome, "Indian Bank").split()) in text
    if outcome in NOT_CLEAR:
        assert "marketable" not in text.lower(), f"'{outcome}' report must not call the title marketable"


# P0-01 acceptance 2 + P0-02 acceptance 1
def test_new_case_report_is_pending_and_empty():
    case_id = new_case(client)
    report = client.get(f"/api/v1/cases/{case_id}/report").json()
    assert report["opinionOutcome"] == "Opinion Pending"
    for field in ("chainOfTitleNarrative", "encumbranceVerificationNotes", "revenueRecordsNotes", "generalObservations"):
        assert report[field] == "", f"{field} must stay empty until the advocate writes it"
    assert report["preDisbursementConditions"] == []
    assert report["postDisbursementConditions"] == []
    assert report["opinionConclusion"].startswith("No legal opinion has been recorded")


# P0-01 acceptance 3
def test_pdf_marks_unwritten_sections_and_draft_status():
    case_id = new_case(client)
    res = client.get(f"/api/v1/cases/{case_id}/report/export-pdf")
    assert res.status_code == 200
    text = pdf_text(res.content)
    assert NOT_WRITTEN in text
    assert "DRAFT" in text
    assert "digitally signed" not in text.lower()
    assert "verified" not in text.lower()


def test_pdf_prints_every_section_the_advocate_wrote():
    text = pdf_text(ReportService.generate_lsr_pdf_bytes(_report(
        "Clear with Pre-Disbursement Conditions",
        chainOfTitleNarrative="Flow narrative X1.",
        encumbranceVerificationNotes="EC note X2.",
        revenueRecordsNotes="Patta note X3.",
        postDisbursementConditions=["Post condition X4."],
        generalObservations="Observation X5.",
    ), CASE_DATA, []))
    for marker in ("X1", "X2", "X3", "X4", "X5"):
        assert marker in text


def test_advocate_text_with_markup_characters_renders():
    case_id = new_case(client)
    client.put(f"/api/v1/cases/{case_id}/report", json={"chainOfTitleNarrative": "Sold by A & B <heirs> to C."})
    res = client.get(f"/api/v1/cases/{case_id}/report/export-pdf")
    assert res.status_code == 200
    assert "Sold by A & B <heirs> to C." in pdf_text(res.content)


# P0-02 acceptance 2
def test_sign_blocked_while_opinion_pending():
    case_id = new_case(client)
    client.put(f"/api/v1/cases/{case_id}/report", json={"chainOfTitleNarrative": "Narrative written."})
    res = client.post(f"/api/v1/cases/{case_id}/report/sign")
    assert res.status_code == 400
    assert "opinion" in res.json()["detail"].lower()


def test_sign_blocked_without_flow_of_title():
    case_id = new_case(client)
    client.put(f"/api/v1/cases/{case_id}/report", json={"opinionOutcome": "Clear and Marketable Title"})
    res = client.post(f"/api/v1/cases/{case_id}/report/sign")
    assert res.status_code == 400
    assert "flow-of-title" in res.json()["detail"].lower()


# P0-02 acceptance 3 + P0-01 signature wording
def test_sign_succeeds_after_opinion_and_narrative():
    case_id = new_case(client)
    client.put(f"/api/v1/cases/{case_id}/report", json={
        "opinionOutcome": "Clear and Marketable Title",
        "chainOfTitleNarrative": "Title flows from the 1998 sale deed to the present vendor.",
    })
    res = client.post(f"/api/v1/cases/{case_id}/report/sign")
    assert res.status_code == 200
    assert res.json()["isSigned"] is True
    text = pdf_text(client.get(f"/api/v1/cases/{case_id}/report/export-pdf").content)
    assert "Approved for issue by the advocate" in text
    assert "DRAFT" not in text


# P0-02 acceptance 4
def test_unknown_opinion_value_rejected():
    case_id = new_case(client)
    res = client.put(f"/api/v1/cases/{case_id}/report", json={"opinionOutcome": "Rejected / Defective Title"})
    assert res.status_code == 422


# P0-01 acceptance 4
def test_no_karnataka_or_false_signature_wording_in_report_code():
    repo = Path(__file__).resolve().parents[2]
    files = [
        repo / "backend/app/services/report_service.py",
        repo / "frontend/src/app/cases/[caseId]/report/page.tsx",
    ]
    for f in files:
        content = f.read_text(encoding="utf-8").lower()
        for banned in ("karnataka", "bengaluru", "digitally signed"):
            assert banned not in content, f"'{banned}' found in {f.name}"
