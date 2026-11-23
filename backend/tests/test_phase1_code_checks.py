"""P1-12: deterministic code checks run alongside the AI (R-42)."""
import json
from unittest.mock import MagicMock, patch

from app.core.config import settings
from app.services.ai_scrutiny_service import AiScrutinyService

SALE = {
    "id": "d-sale", "file_name": "sale_deed.pdf", "doc_type": "Sale Deed / Title Deed", "doc_date": None,
    "pages": [{"page_number": 1, "raw_text": "The vendor acquired the property under a settlement deed of 2005."}],
}
SHORT_TAMIL_EC = {
    "id": "d-ec", "file_name": "EC.pdf", "doc_type": "Encumbrance Certificate (EC)", "doc_date": None,
    "pages": [{"page_number": 1, "raw_text": "11 ஆண்டுகளுக்கு 01-Jan-2015 (முதல்) 22-Jan-2025 வரை"}],
}
AI_FINDING = {
    "title": "Parent deed not furnished", "category": "Missing Mandatory Document", "severity": "warning",
    "description": "The settlement deed of 2005 is referred to but not furnished.",
    "source_doc_name": "sale_deed.pdf", "page_number": 1,
    "evidence_snippet": "acquired the property under a settlement deed of 2005",
}


def with_ai(docs, ai_findings=(AI_FINDING,)):
    response = MagicMock()
    response.text = json.dumps({"findings": list(ai_findings)})
    client = MagicMock()
    client.models.generate_content.return_value = response
    with patch("google.genai.Client", return_value=client), patch.object(settings, "GEMINI_API_KEY", "test-key"):
        return AiScrutinyService.analyze_case_documents({"boundary_east": ""}, docs)


def rules_only(docs):
    with patch.object(settings, "GEMINI_API_KEY", ""):
        return AiScrutinyService.analyze_case_documents({"boundary_east": ""}, docs)


def by_source(findings, source):
    return [f for f in findings if f["detection_source"] == source]


def test_short_ec_is_flagged_even_when_the_ai_answers():
    findings = with_ai([SALE, SHORT_TAMIL_EC])
    assert [f["title"] for f in by_source(findings, "gemini")] == ["Parent deed not furnished"]
    code = [f for f in by_source(findings, "rule_engine") if f["title"].startswith("EC ")]
    assert len(code) == 1 and code[0]["title"].startswith("EC Covers Only"), [f["title"] for f in code]
    assert code[0]["source_doc_id"] == "d-ec"


def test_missing_ec_is_flagged_even_when_the_ai_answers():
    # The other code checks (e.g. revenue records, P1-18) also run; this test is about the EC.
    code = [f for f in by_source(with_ai([SALE]), "rule_engine") if "Encumbrance" in f["title"]]
    assert [f["title"] for f in code] == ["Missing Mandatory Form 15 Encumbrance Certificate"]
    assert code[0]["source_doc_id"] is None, "a finding about the whole file is not pinned to a document (R-05)"


def test_heuristic_rules_stay_out_of_the_ai_path():
    titles = [f["title"] for f in with_ai([SALE, SHORT_TAMIL_EC])]
    assert not any(t.startswith(("Prior Link Deeds Needed", "Title Flow Period Not Detected")) for t in titles)
    assert not any(t.startswith("Schedule Boundary") for t in titles)


def test_ai_findings_are_not_removed_when_they_overlap_a_code_check():
    overlapping = dict(AI_FINDING, title="EC does not cover 30 years", category="Encumbrance / Charge",
                       source_doc_name="EC.pdf", evidence_snippet="01-Jan-2015 (முதல்) 22-Jan-2025 வரை")
    findings = with_ai([SALE, SHORT_TAMIL_EC], ai_findings=[overlapping])
    assert by_source(findings, "gemini"), "the advocate decides on overlaps; nothing is hidden"
    assert by_source(findings, "rule_engine")


def test_rule_engine_fallback_runs_code_checks_once():
    findings = rules_only([SALE, SHORT_TAMIL_EC])
    ec = [f for f in findings if f["title"].startswith("EC ")]
    assert len(ec) == 1
    assert all(f["detection_source"] == "rule_engine" for f in findings)
    assert any(f["title"].startswith(("Prior Link Deeds Needed", "Title Flow Period Not Detected")) for f in findings), "fallback keeps its other rules"


def test_no_documents_is_reported_by_the_code_checks():
    findings = rules_only([])
    assert [f["title"] for f in findings] == ["No Documents Ingested for Title Scrutiny"]


# ---------------------------------------------------------------- structured output (P1-12)

def test_gemini_is_given_a_strict_output_schema():
    response = MagicMock()
    response.text = json.dumps({"findings": [AI_FINDING]})
    client = MagicMock()
    client.models.generate_content.return_value = response
    with patch("google.genai.Client", return_value=client), patch.object(settings, "GEMINI_API_KEY", "test-key"):
        AiScrutinyService.analyze_case_documents({"boundary_east": ""}, [SALE])
    config = client.models.generate_content.call_args.kwargs["config"]
    schema = config.response_schema.model_json_schema()
    item = schema["$defs"]["GeminiFinding"]
    assert {"title", "category", "severity", "evidence_snippet"} <= set(item["properties"])
    assert "ai_confidence" not in item["properties"], "a model's self-reported confidence is not asked for (ADR-0004)"
    assert "Other Observation" in item["properties"]["category"]["enum"]


def test_missing_confidence_is_not_invented_and_issue_key_is_used_as_title():
    finding = {k: v for k, v in AI_FINDING.items() if k != "title"}
    finding["issue"] = "Parent deed not furnished"
    ai = by_source(with_ai([SALE], ai_findings=[finding]), "gemini")
    assert ai[0]["title"] == "Parent deed not furnished"
    assert ai[0]["ai_confidence"] == 0.0, "the old default invented 0.95"


def test_unknown_title_flow_period_is_not_reported_as_zero_years():
    undated = {"id": "d1", "file_name": "deed.pdf", "doc_type": "Sale Deed / Title Deed", "doc_date": None,
               "pages": [{"page_number": 1, "raw_text": "A deed with no readable date."}]}
    titles = [f["title"] for f in rules_only([undated])]
    assert "Title Flow Period Not Detected — Check Prior Link Deeds" in titles
    assert not any("0 Years" in t for t in titles)
