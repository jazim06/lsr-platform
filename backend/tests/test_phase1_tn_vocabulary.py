"""P1-06: Tamil Nadu document types and vocabulary (R-01)."""
import re
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.tn_documents import DOCUMENT_TYPES, DOCUMENT_TYPE_VALUES
from app.main import app
from app.services.ai_scrutiny_service import SYSTEM_LEGAL_PROMPT, AiScrutinyService
from tests.phase0_helpers import new_case, pdf_text

client = TestClient(app)
REPO = Path(__file__).resolve().parents[2]
FRONTEND_TYPES = REPO / "frontend" / "src" / "lib" / "document-types.ts"

# User-visible Karnataka terms that must not come back (R-01). Field names such as
# khataNumber / khata_number are kept on purpose to avoid a schema change.
KARNATAKA = re.compile(r"\bRTC\b|BBMP|Kaveri|\bBDA\b|BMRDA|Bangalore|Bengaluru|e-Khata|A-Khata|"
                       r"Khata (Certificate|Extract|Assessment)|Khata /|pahani|phodi|DC Conversion", re.IGNORECASE)
ALLOWED_LINES = ("Do not use other states' terms",)


@pytest.mark.skipif(not FRONTEND_TYPES.exists(), reason="frontend sources not present")
def test_frontend_document_types_match_the_backend_list():
    ts = FRONTEND_TYPES.read_text(encoding="utf-8")
    found = re.findall(r'\{ value: "([^"]+)", tamil: "([^"]+)", group: "([^"]+)" \}', ts)
    backend = [(str(d["value"]), str(d["tamil"]), str(d["group"])) for d in DOCUMENT_TYPES]
    assert found == backend


def test_no_karnataka_terms_in_runtime_code():
    hits = []
    for root in (REPO / "backend" / "app", REPO / "frontend" / "src"):
        if not root.exists():
            continue
        for path in list(root.rglob("*.py")) + list(root.rglob("*.ts")) + list(root.rglob("*.tsx")):
            for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if KARNATAKA.search(line) and not any(a in line for a in ALLOWED_LINES):
                    hits.append(f"{path.relative_to(REPO)}:{no}: {line.strip()[:100]}")
    assert hits == []


def test_ec_and_prior_deed_rules_still_match_their_types():
    assert "Encumbrance Certificate (EC)" in DOCUMENT_TYPE_VALUES
    assert any("prior" in v.lower() for v in DOCUMENT_TYPE_VALUES)


def test_ai_prompt_has_tamil_nadu_context():
    for term in ("Tamil Nadu", "TNREGINET", "பட்டா / சிட்டா", "வில்லங்கச் சான்று", "DTCP or CMDA", "Never translate"):
        assert term in SYSTEM_LEGAL_PROMPT, term
    assert "{glossary}" not in SYSTEM_LEGAL_PROMPT


def _deed(text: str) -> dict:
    return {"id": "d1", "file_name": "deed.pdf", "doc_type": "Sale Deed / Title Deed", "doc_date": None,
            "pages": [{"page_number": 1, "raw_text": text}]}


AGRI_FINDING = {
    "title": "Agricultural land: conversion not shown", "category": "Other Observation", "severity": "warning",
    "description": "The land is described as agricultural; no land conversion order is furnished.",
    "source_doc_id": "d1", "source_doc_name": "deed.pdf", "page_number": 1, "evidence_snippet": "",
}


def test_agricultural_finding_on_a_tamil_document_is_kept():
    deed = _deed("இந்த சொத்து புன்செய் நிலம் ஆகும். கிராமம் மதுரவாயல், புல எண் 12/3. " * 3)
    assert AiScrutinyService._verify_and_ground_finding(dict(AGRI_FINDING), [deed]) is not None


def test_agricultural_finding_without_any_agricultural_text_is_still_discarded():
    deed = _deed("This sale deed conveys a residential house site in an approved layout at Velachery, Chennai. " * 2)
    assert AiScrutinyService._verify_and_ground_finding(dict(AGRI_FINDING), [deed]) is None


def test_tamil_mortgage_recital_is_flagged_by_the_fallback_rules():
    deed = _deed("இந்த சொத்தின் மீது இந்தியன் வங்கியில் அடமானம் உள்ளது. விற்பனையாளர் கடனை முழுமையாக செலுத்தவில்லை.")
    with patch.object(settings, "GEMINI_API_KEY", ""):
        findings = AiScrutinyService.analyze_case_documents({"boundary_east": ""}, [deed])
    assert any(f["category"] == "Encumbrance / Charge" and "அடமான" in f["evidence_snippet"] for f in findings)


def test_ec_detected_from_a_tamil_file_name():
    ec = {"id": "e1", "file_name": "வில்லங்கச் சான்று.pdf", "doc_type": "Other Ancillary Document", "doc_date": None,
          "pages": [{"page_number": 1, "raw_text": "01-Jan-2015 (முதல்) 22-Jan-2025 வரை"}]}
    titles = [f["title"] for f in AiScrutinyService._code_checks([_deed("x" * 30), ec])]
    assert not any(t.startswith("Missing Mandatory Form 15") for t in titles)


def test_report_labels_patta_not_khata():
    case_id = new_case(client)
    text = pdf_text(client.get(f"/api/v1/cases/{case_id}/report/export-pdf").content)
    assert "Patta No.: Not entered" in text
    assert "Khata" not in text
