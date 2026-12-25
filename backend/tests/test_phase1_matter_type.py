"""P1-23: matter type. Bank matters work as before; individual and corporate clients need no bank,
get a title verification report and a requirements letter addressed to them. All names are fictional."""
from fastapi.testclient import TestClient

from app.main import app
from app.services.ai_scrutiny_service import (
    CLIENT_LEGAL_PROMPT,
    SYSTEM_LEGAL_PROMPT,
    AiScrutinyService,
    system_prompt_for,
)
from app.services.report_service import opinion_conclusion, outcome_label
from tests.phase0_helpers import new_case, pdf_text

client = TestClient(app)

CLIENT_CASE = {
    "matterType": "individual",
    "clientRole": "Prospective Purchaser",
    "borrowerName": "S. Kavitha",
    "propertyAddress": "Plot 9, Perungudi, Chennai",
}


def new_client_case(**overrides) -> str:
    payload = {**CLIENT_CASE, **overrides}
    res = client.post("/api/v1/cases", json=payload)
    assert res.status_code == 201, res.text
    return res.json()["id"]


def approved_query(case_id: str, text: str) -> None:
    q = client.post(f"/api/v1/cases/{case_id}/queries", json={"title": "Patta", "draftText": text}).json()
    assert client.patch(f"/api/v1/queries/{q['id']}", json={"status": "Approved"}).status_code == 200


# --- intake ---------------------------------------------------------------------

def test_existing_style_payload_is_a_bank_matter():
    case = client.get(f"/api/v1/cases/{new_case(client)}").json()
    assert case["matterType"] == "bank"
    assert case["clientRole"] is None
    assert case["bankName"] == "Indian Bank"


def test_bank_matter_still_needs_a_bank():
    res = client.post("/api/v1/cases", json={"borrowerName": "R. Anand", "propertyAddress": "Plot 1, Adyar",
                                             "bankName": "  "})
    assert res.status_code == 422


def test_client_matter_needs_no_bank_branch_loan_or_survey():
    case = client.get(f"/api/v1/cases/{new_client_case()}").json()
    assert case["matterType"] == "individual"
    assert case["clientRole"] == "Prospective Purchaser"
    assert case["bankName"] == "" and case["branch"] == "" and case["loanAmount"] == ""
    assert case["surveyNumber"] == ""


def test_client_matter_needs_a_client_role():
    res = client.post("/api/v1/cases", json={**CLIENT_CASE, "clientRole": None})
    assert res.status_code == 422
    res = client.post("/api/v1/cases", json={**CLIENT_CASE, "clientRole": "Friend of the vendor"})
    assert res.status_code == 422


def test_client_matter_ignores_bank_fields_sent_with_it():
    case_id = new_client_case(matterType="corporate", clientRole="Developer / Builder",
                              bankName="Indian Bank", branch="T. Nagar", loanAmount="10,00,000")
    case = client.get(f"/api/v1/cases/{case_id}").json()
    assert case["matterType"] == "corporate"
    assert case["bankName"] == "" and case["branch"] == "" and case["loanAmount"] == ""


def test_name_and_address_are_required_for_every_matter():
    assert client.post("/api/v1/cases", json={**CLIENT_CASE, "borrowerName": " "}).status_code == 422
    assert client.post("/api/v1/cases", json={**CLIENT_CASE, "propertyAddress": ""}).status_code == 422


def test_report_number_follows_the_matter_type():
    bank = client.get(f"/api/v1/cases/{new_case(client)}/report").json()
    assert bank["reportRefNumber"].startswith("LSR/INDI/")
    tvr = client.get(f"/api/v1/cases/{new_client_case()}/report").json()
    assert tvr["reportRefNumber"].startswith("TVR/")


def test_patch_keeps_bank_fields_off_a_client_matter_and_updates_the_role():
    case_id = new_client_case()
    res = client.patch(f"/api/v1/cases/{case_id}", json={"bankName": "HDFC Bank", "clientRole": "Owner / Vendor"})
    assert res.status_code == 200
    assert res.json()["bankName"] == ""
    assert res.json()["clientRole"] == "Owner / Vendor"


def test_patch_cannot_blank_the_bank_of_a_bank_matter():
    res = client.patch(f"/api/v1/cases/{new_case(client)}", json={"bankName": ""})
    assert res.status_code == 422


# --- report and letter ------------------------------------------------------------

def test_client_report_pdf_has_no_bank_wording():
    case_id = new_client_case()
    client.put(f"/api/v1/cases/{case_id}/report", json={"opinionOutcome": "Clear and Marketable Title"})
    text = pdf_text(client.get(f"/api/v1/cases/{case_id}/report/export-pdf").content)
    assert "TITLE VERIFICATION REPORT" in text
    assert "LEGAL SCRUTINY REPORT" not in text
    assert "Client: S. Kavitha" in text and "Prospective Purchaser" in text
    assert "CONDITIONS BEFORE THE TRANSACTION" in text and "PRE-DISBURSEMENT" not in text
    assert "S. Kavitha may purchase the Schedule Property" in text
    for bank_word in ("Bank:", "Loan Amount", "equitable mortgage", "the Bank"):
        assert bank_word not in text
    assert "Survey No.: Not entered" in text


def test_bank_report_pdf_is_unchanged():
    case_id = new_case(client)
    client.put(f"/api/v1/cases/{case_id}/report", json={"opinionOutcome": "Clear and Marketable Title"})
    text = pdf_text(client.get(f"/api/v1/cases/{case_id}/report/export-pdf").content)
    assert "LEGAL SCRUTINY REPORT (TITLE OPINION)" in text
    assert "valid equitable mortgage can be created in favour of Indian Bank" in text
    assert "PRE-DISBURSEMENT CONDITIONS" in text


def test_client_letter_is_addressed_to_the_client():
    # Tamil names print correctly (test_phase1_pdf_tamil reads them back by OCR); text extraction
    # returns shaped Tamil in display order, so this test uses a Latin name.
    case_id = new_client_case(borrowerName="M. Selvi")
    approved_query(case_id, "Please furnish the patta in the vendor's name.")
    res = client.get(f"/api/v1/cases/{case_id}/queries/letter.pdf")
    assert res.status_code == 200
    assert "Requirements_" in res.headers["content-disposition"]
    text = pdf_text(res.content)
    assert "To M. Selvi" in text
    assert "Verification of title documents" in text
    assert "Kindly furnish the above" in text
    for bank_word in ("Branch Manager", "Borrower", "from the borrower"):
        assert bank_word not in text


def test_bank_letter_still_goes_to_the_branch_manager():
    case_id = new_case(client)
    approved_query(case_id, "Please furnish the patta.")
    res = client.get(f"/api/v1/cases/{case_id}/queries/letter.pdf")
    assert "Bank_Queries_" in res.headers["content-disposition"]
    text = pdf_text(res.content)
    assert "The Branch Manager" in text and "Indian Bank" in text


def test_client_opinion_wording_per_outcome_and_role():
    purchaser = dict(matter_type="individual", client_name="S. Kavitha", client_role="Prospective Purchaser")
    owner = dict(matter_type="individual", client_name="S. Kavitha", client_role="Owner / Vendor")
    assert "may purchase" in opinion_conclusion("Clear and Marketable Title", "", **purchaser)
    assert "purchase" not in opinion_conclusion("Clear and Marketable Title", "", **owner)
    assert "not to purchase" in opinion_conclusion("Defective Title - Unfit for Mortgage", "", **purchaser)
    assert "mortgage" not in opinion_conclusion("Defective Title - Unfit for Mortgage", "", **purchaser).lower()
    assert "requested from S. Kavitha" in opinion_conclusion("Awaiting Critical Query Resolution", "", **owner)
    # Nothing is concluded until the advocate chooses an outcome (ADR-0001).
    assert "No legal opinion has been recorded yet" in opinion_conclusion("Opinion Pending", "", **purchaser)
    assert outcome_label("Defective Title - Unfit for Mortgage", "individual") == "Defective Title"
    assert outcome_label("Defective Title - Unfit for Mortgage", "bank") == "Defective Title - Unfit for Mortgage"


# --- AI instructions --------------------------------------------------------------

def test_bank_prompt_is_unchanged_and_client_prompt_has_no_bank():
    assert system_prompt_for("bank") is SYSTEM_LEGAL_PROMPT
    assert system_prompt_for(None) is SYSTEM_LEGAL_PROMPT  # cases created before P1-23
    assert system_prompt_for("individual") is CLIENT_LEGAL_PROMPT
    assert system_prompt_for("corporate") is CLIENT_LEGAL_PROMPT
    assert "bank manager" not in CLIENT_LEGAL_PROMPT
    assert "Bank Legal Scrutiny Report" not in CLIENT_LEGAL_PROMPT
    assert "There is no bank or loan in this matter." in CLIENT_LEGAL_PROMPT


def test_user_prompt_names_the_client_not_a_borrower():
    client_prompt = AiScrutinyService._user_prompt({"matter_type": "individual", "borrower_name": "S. Kavitha"}, "")
    assert "- Client: S. Kavitha" in client_prompt and "Borrower" not in client_prompt
    bank_prompt = AiScrutinyService._user_prompt({"matter_type": "bank", "borrower_name": "R. Anand"}, "")
    assert "- Borrower: R. Anand" in bank_prompt


def test_code_checks_do_not_address_the_bank():
    # No documents: the "no documents" and "no EC" checks run. Their text must suit a client matter too.
    findings = AiScrutinyService._code_checks([])
    joined = " ".join(f"{f.get('description', '')} {f.get('suggested_query_text', '')}" for f in findings)
    assert "Bank title scrutiny" not in joined and "Borrower" not in joined
