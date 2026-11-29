"""P1-21: the AI provider is a setting (Gemini API, Vertex AI, OpenAI-compatible), with one call policy."""
import json
import logging
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services import ai_providers
from app.services import ai_scrutiny_service as svc
from app.services.ai_scrutiny_service import SYSTEM_LEGAL_PROMPT, AiScrutinyService

SALE = {
    "id": "d-sale", "file_name": "sale_deed.pdf", "doc_type": "Sale Deed / Title Deed", "doc_date": None,
    "pages": [{"page_number": 1, "raw_text": "The vendor acquired the property under a settlement deed of 2005."}],
}
FINDING = {
    "title": "Parent deed not furnished", "category": "Missing Mandatory Document", "severity": "warning",
    "description": "The settlement deed of 2005 is referred to but not furnished.",
    "source_doc_name": "sale_deed.pdf", "page_number": 1,
    "evidence_snippet": "acquired the property under a settlement deed of 2005", "suggested_query_text": "Furnish it.",
}


class Resp:
    def __init__(self, status_code=200, content=None, text=""):
        self.status_code = status_code
        self._content = content
        self.text = text

    def json(self):
        return {"choices": [{"message": {"role": "assistant", "content": self._content}}]}


def answer(content=None):
    return Resp(200, json.dumps({"findings": [FINDING]}) if content is None else content)


@pytest.fixture
def openai_compat(monkeypatch):
    """AI_PROVIDER=openai_compatible with a fake HTTP server; returns run(responses) -> (findings, requests)."""
    monkeypatch.setattr(settings, "AI_PROVIDER", "openai_compatible")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_BASE_URL", "http://localhost:11434/v1/")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_API_KEY", "test-key")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_MODEL", "open-model")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_FALLBACK_MODELS", "")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_JSON_MODE", "json_schema")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_EXTRA_BODY", "")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(settings, "GEMINI_RETRIES", 2)
    monkeypatch.setattr(settings, "GEMINI_TIMEOUT_SECONDS", 30.0)
    monkeypatch.setattr(settings, "GEMINI_TOTAL_BUDGET_SECONDS", 100.0)
    monkeypatch.setattr(svc, "_sleep", lambda _s: None)
    monkeypatch.setattr(svc, "_clock", lambda: 0.0)

    def run(responses):
        requests, effects = [], list(responses)

        def post(url, json, headers, timeout):
            requests.append({"url": url, "json": json, "headers": headers, "timeout": timeout})
            effect = effects.pop(0)
            if isinstance(effect, Exception):
                raise effect
            return effect

        monkeypatch.setattr(ai_providers, "_post", post)
        return AiScrutinyService.analyze_case_documents({"boundary_east": ""}, [SALE]), requests

    return run


# ---------------------------------------------------------------- OpenAI-compatible

def test_openai_compatible_request_and_labelled_findings(openai_compat):
    findings, requests = openai_compat([answer()])
    req = requests[0]
    assert req["url"] == "http://localhost:11434/v1/chat/completions"
    assert req["headers"]["Authorization"] == "Bearer test-key"
    assert req["json"]["model"] == "open-model"
    assert req["json"]["messages"][0] == {"role": "system", "content": SYSTEM_LEGAL_PROMPT}
    schema = req["json"]["response_format"]["json_schema"]["schema"]
    item = schema["properties"]["findings"]["items"]
    assert "Other Observation" in item["properties"]["category"]["enum"]
    assert "ai_confidence" not in item["properties"], "no self-reported confidence (ADR-0004)"
    assert 0 < req["timeout"] <= 30.0

    ai_findings = [f for f in findings if f["detection_source"] == "other_ai"]
    assert [f["title"] for f in ai_findings] == ["Parent deed not furnished"]
    assert ai_findings[0]["ai_model"] == "open-model"
    assert not any(f["detection_source"] == "gemini" for f in findings), "a non-Gemini model is never labelled Gemini"
    assert any(f["detection_source"] == "rule_engine" for f in findings), "code checks still run (P1-12)"


def test_reasoning_block_and_markdown_fence_are_stripped(openai_compat):
    content = "<think>The deed cites a settlement deed...</think>\n```json\n" + json.dumps({"findings": [FINDING]}) + "\n```"
    findings, _ = openai_compat([answer(content)])
    assert [f["title"] for f in findings if f["detection_source"] == "other_ai"] == ["Parent deed not furnished"]


@pytest.mark.parametrize("mode, expected", [("json_object", {"type": "json_object"}), ("none", None)])
def test_json_mode_for_servers_without_structured_output(openai_compat, monkeypatch, mode, expected):
    monkeypatch.setattr(settings, "OPENAI_COMPAT_JSON_MODE", mode)
    _, requests = openai_compat([answer()])
    assert requests[0]["json"].get("response_format") == expected


def test_extra_body_is_merged(openai_compat, monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_COMPAT_EXTRA_BODY", '{"chat_template_kwargs": {"enable_thinking": false}}')
    _, requests = openai_compat([answer()])
    assert requests[0]["json"]["chat_template_kwargs"] == {"enable_thinking": False}


def test_rate_limit_is_retried_then_answers(openai_compat):
    findings, requests = openai_compat([Resp(429, text="slow down"), answer()])
    assert len(requests) == 2
    assert any(f["detection_source"] == "other_ai" for f in findings)


def test_rejected_key_stops_without_trying_other_models(openai_compat, monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_COMPAT_FALLBACK_MODELS", "second-model")
    findings, requests = openai_compat([Resp(401, text="bad key")])
    assert len(requests) == 1
    assert all(f["detection_source"] == "rule_engine" for f in findings), "rule checks only, labelled as such"


def test_unknown_model_falls_back_to_the_next(openai_compat, monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_COMPAT_FALLBACK_MODELS", "second-model")
    findings, requests = openai_compat([Resp(404, text="model not found"), answer()])
    assert [r["json"]["model"] for r in requests] == ["open-model", "second-model"]
    assert [f["ai_model"] for f in findings if f["detection_source"] == "other_ai"] == ["second-model"]


def test_unusable_answer_runs_the_rule_engine(openai_compat):
    findings, _ = openai_compat([answer("I cannot help with that.")])
    assert all(f["detection_source"] == "rule_engine" for f in findings)


def test_error_body_is_not_logged_in_production(openai_compat, monkeypatch, caplog):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    caplog.set_level(logging.WARNING)
    openai_compat([Resp(400, text="invalid request: 'The vendor acquired the property under a settlement deed'")])
    assert "HTTP 400" in caplog.text
    assert "vendor acquired" not in caplog.text, "an error body can echo document text (CLAUDE.md rule 6)"


# ---------------------------------------------------------------- Vertex AI

def test_vertex_uses_project_and_region_not_an_api_key(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "vertex")
    monkeypatch.setattr(settings, "VERTEX_PROJECT", "demo-project")
    monkeypatch.setattr(settings, "VERTEX_LOCATION", "asia-south1")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    response = MagicMock()
    response.text = json.dumps({"findings": [FINDING]})
    client = MagicMock()
    client.models.generate_content.return_value = response
    with patch("google.genai.Client", return_value=client) as make_client:
        findings = AiScrutinyService.analyze_case_documents({"boundary_east": ""}, [SALE])
    kwargs = make_client.call_args.kwargs
    assert kwargs["vertexai"] is True and kwargs["project"] == "demo-project" and kwargs["location"] == "asia-south1"
    assert "api_key" not in kwargs
    assert [f["title"] for f in findings if f["detection_source"] == "gemini"] == ["Parent deed not furnished"]


def test_vertex_without_project_runs_rule_checks_only(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "vertex")
    monkeypatch.setattr(settings, "VERTEX_PROJECT", "")
    with patch("google.genai.Client") as make_client:
        findings = AiScrutinyService.analyze_case_documents({"boundary_east": ""}, [SALE])
    make_client.assert_not_called()
    assert all(f["detection_source"] == "rule_engine" for f in findings)


# ---------------------------------------------------------------- settings checks (fail closed)

def test_config_problems_name_the_missing_setting(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    assert ai_providers.config_problem() == "GEMINI_API_KEY is not set"
    monkeypatch.setattr(settings, "AI_PROVIDER", "openai_compatible")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_BASE_URL", "")
    assert ai_providers.config_problem() == "OPENAI_COMPAT_BASE_URL is not set"
    monkeypatch.setattr(settings, "OPENAI_COMPAT_BASE_URL", "http://localhost:8001/v1")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_MODEL", "")
    assert ai_providers.config_problem() == "OPENAI_COMPAT_MODEL is not set"


def test_missing_key_does_not_block_production_startup(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    assert ai_providers.production_blocker() is None, "rule checks only, and the UI says so"


def test_unknown_provider_blocks_production(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "openia")
    assert "not one of gemini, vertex, openai_compatible" in ai_providers.config_problem()
    monkeypatch.setattr(settings, "APP_ENV", "production")
    assert ai_providers.production_blocker()


def test_nvidia_trial_endpoint_is_refused_in_production(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "openai_compatible")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_BASE_URL", "https://integrate.api.nvidia.com/v1")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_EXTRA_BODY", "")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_JSON_MODE", "json_schema")
    assert ai_providers.config_problem() is None, "allowed for testing with fictional documents"
    monkeypatch.setattr(settings, "APP_ENV", "production")
    blocker = ai_providers.production_blocker()
    assert blocker and "testing only" in blocker
    assert ai_providers.config_problem() == blocker


def test_invalid_extra_body_is_a_misconfiguration(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "openai_compatible")
    monkeypatch.setattr(settings, "OPENAI_COMPAT_EXTRA_BODY", "{enable_thinking: false}")
    assert "not valid JSON" in ai_providers.config_problem()


def test_health_details_report_the_provider(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "vertex")
    monkeypatch.setattr(settings, "VERTEX_PROJECT", "")
    body = TestClient(app).get("/api/v1/health/details").json()
    assert body["ai_provider"] == "vertex"
    assert body["ai_service_configured"] is False and body["ai_problem"] == "VERTEX_PROJECT is not set"
