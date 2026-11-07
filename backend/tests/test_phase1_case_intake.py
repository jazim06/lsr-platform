"""R-45/R-46: case intake keeps blank fields blank and numbers cases by the current year."""
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app
from tests.phase0_helpers import new_case, pdf_text

client = TestClient(app)


def test_server_numbers_a_case_with_the_current_year():
    case_id = new_case(client)
    case = client.get(f"/api/v1/cases/{case_id}").json()
    assert case["caseNumber"].startswith(f"LSR-{datetime.now(timezone.utc).year}-")


def test_blank_boundaries_print_as_not_entered_in_the_report():
    case_id = new_case(client)  # no boundaries given
    text = pdf_text(client.get(f"/api/v1/cases/{case_id}/report/export-pdf").content)
    assert "North: Not entered" in text and "East: Not entered" in text
    for invented in ("As per deed", "Adjacent Property", "South: Road"):
        assert invented not in text


def test_entered_boundaries_are_printed_as_entered():
    case_id = new_case(client, boundaries={"north": "Survey No. 122", "south": "20 ft road", "east": "", "west": ""})
    text = pdf_text(client.get(f"/api/v1/cases/{case_id}/report/export-pdf").content)
    assert "North: Survey No. 122" in text and "South: 20 ft road" in text and "East: Not entered" in text
