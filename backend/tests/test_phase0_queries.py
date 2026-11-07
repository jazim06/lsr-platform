"""P0-05: the advocate approval gate for bank queries, and the bank letter PDF (ADR-0002)."""
from fastapi.testclient import TestClient

from app.main import app
from tests.phase0_helpers import new_case, pdf_text

client = TestClient(app)


def create_query(case_id: str, title: str = "Patta not furnished", text: str = "Please furnish the current patta.") -> dict:
    res = client.post(f"/api/v1/cases/{case_id}/queries", json={"title": title, "draftText": text})
    assert res.status_code == 201, res.text
    return res.json()


def patch_query(query_id: str, **body):
    return client.patch(f"/api/v1/queries/{query_id}", json=body)


# acceptance 1
def test_new_query_has_no_approved_text():
    q = create_query(new_case(client))
    assert q["status"] == "Draft"
    assert q["lawyerApprovedText"] is None


# acceptance 2
def test_approving_snapshots_the_wording():
    q = create_query(new_case(client))
    res = patch_query(q["id"], status="Approved")
    assert res.status_code == 200
    assert res.json()["status"] == "Approved"
    assert res.json()["lawyerApprovedText"] == "Please furnish the current patta."


def test_approving_with_edited_wording_uses_that_wording():
    q = create_query(new_case(client))
    res = patch_query(q["id"], status="Approved", lawyerApprovedText="Please furnish patta No. 1187 in the vendor's name.")
    assert res.json()["lawyerApprovedText"] == "Please furnish patta No. 1187 in the vendor's name."


# acceptance 3
def test_editing_an_approved_query_returns_it_to_draft():
    q = create_query(new_case(client))
    patch_query(q["id"], status="Approved")
    res = patch_query(q["id"], draftText="Please furnish patta and chitta.")
    assert res.json()["status"] == "Draft"
    assert res.json()["lawyerApprovedText"] is None

    # The frontend edits wording through lawyerApprovedText; that is also an edit, not an approval.
    patch_query(q["id"], status="Approved")
    res2 = patch_query(q["id"], lawyerApprovedText="Please furnish patta, chitta and adangal.")
    assert res2.json()["status"] == "Draft"
    assert res2.json()["lawyerApprovedText"] is None
    assert res2.json()["draftText"] == "Please furnish patta, chitta and adangal."


# acceptance 4
def test_draft_cannot_be_marked_sent_to_bank():
    q = create_query(new_case(client))
    res = patch_query(q["id"], status="Sent to Bank")
    assert res.status_code == 400


def test_sent_query_cannot_be_edited():
    q = create_query(new_case(client))
    patch_query(q["id"], status="Approved")
    assert patch_query(q["id"], status="Sent to Bank").status_code == 200
    res = patch_query(q["id"], draftText="Changed after sending")
    assert res.status_code == 400


# acceptance 7
def test_unknown_status_rejected():
    q = create_query(new_case(client))
    assert patch_query(q["id"], status="Emailed").status_code == 422


# acceptance 6
def test_letter_requires_an_approved_query():
    case_id = new_case(client)
    create_query(case_id)
    res = client.get(f"/api/v1/cases/{case_id}/queries/letter.pdf")
    assert res.status_code == 409


# acceptance 5
def test_letter_contains_only_approved_and_sent_queries():
    case_id = new_case(client)
    approved = create_query(case_id, "Patta", "APPROVED-WORDING furnish patta.")
    sent = create_query(case_id, "EC", "SENT-WORDING furnish EC for 1995 to 2010.")
    draft = create_query(case_id, "FMB", "DRAFT-WORDING furnish FMB sketch.")
    waived = create_query(case_id, "Tax", "WAIVED-WORDING furnish tax receipt.")
    patch_query(approved["id"], status="Approved")
    patch_query(sent["id"], status="Approved")
    patch_query(sent["id"], status="Sent to Bank")
    patch_query(waived["id"], status="Waived")
    assert draft["status"] == "Draft"

    res = client.get(f"/api/v1/cases/{case_id}/queries/letter.pdf")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    text = pdf_text(res.content)
    assert "APPROVED-WORDING" in text and "SENT-WORDING" in text
    assert "DRAFT-WORDING" not in text and "WAIVED-WORDING" not in text
    assert "Indian Bank" in text
