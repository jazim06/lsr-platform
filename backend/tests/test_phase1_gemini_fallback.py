"""P1-11: Gemini retries transient errors, falls back to other models, and uses a real timeout (R-38)."""
import json
from unittest.mock import MagicMock, patch

import pytest
from google.genai import errors as genai_errors

from app.core.config import settings
from app.services import ai_scrutiny_service as svc
from app.services.ai_scrutiny_service import AiScrutinyService, classify_gemini_error, gemini_model_chain

SALE = {
    "id": "d-sale", "file_name": "sale_deed.pdf", "doc_type": "Sale Deed / Title Deed", "doc_date": None,
    "pages": [{"page_number": 1, "raw_text": "The vendor acquired the property under a settlement deed of 2005."}],
}
FINDING = {
    "title": "Parent deed not furnished", "category": "Missing Mandatory Document", "severity": "warning",
    "description": "The settlement deed of 2005 is referred to but not furnished.",
    "source_doc_name": "sale_deed.pdf", "page_number": 1,
    "evidence_snippet": "acquired the property under a settlement deed of 2005",
}


def ok_response():
    r = MagicMock()
    r.text = json.dumps({"findings": [FINDING]})
    return r


def server_error(code=503, status="UNAVAILABLE"):
    return genai_errors.ServerError(code, {"error": {"code": code, "message": "high demand", "status": status}})


def client_error(code, status):
    return genai_errors.ClientError(code, {"error": {"code": code, "message": status, "status": status}})


class ConnectTimeout(Exception):
    """Same class name as the httpx error the client raises on a timeout."""


@pytest.fixture
def gemini(monkeypatch):
    """Runs analyze_case_documents with a fake Gemini client; returns (findings, calls, sleeps, client_kwargs)."""
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "primary-model")
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", "fallback-model")
    monkeypatch.setattr(settings, "GEMINI_RETRIES", 2)
    monkeypatch.setattr(settings, "GEMINI_TIMEOUT_SECONDS", 60.0)
    monkeypatch.setattr(settings, "GEMINI_TOTAL_BUDGET_SECONDS", 100.0)
    sleeps = []
    monkeypatch.setattr(svc, "_sleep", sleeps.append)

    def run(side_effect, seconds_per_call=0.0):
        calls, client_kwargs = [], {}
        effects = list(side_effect)
        clock = {"now": 0.0}
        monkeypatch.setattr(svc, "_clock", lambda: clock["now"])
        run.configs = []

        def generate_content(model, contents, config):
            calls.append(model)
            run.configs.append(config)
            clock["now"] += seconds_per_call
            effect = effects.pop(0)
            if isinstance(effect, Exception):
                raise effect
            return effect

        def make_client(**kwargs):
            client_kwargs.update(kwargs)
            c = MagicMock()
            c.models.generate_content.side_effect = generate_content
            return c

        with patch("google.genai.Client", side_effect=make_client):
            findings = AiScrutinyService.analyze_case_documents({"boundary_east": ""}, [SALE])
        return findings, calls, sleeps, client_kwargs

    return run


def test_overloaded_model_is_retried_then_answers(gemini):
    findings, calls, sleeps, _ = gemini([server_error(), server_error(), ok_response()])
    assert calls == ["primary-model"] * 3
    assert len(sleeps) == 2
    assert findings[0]["detection_source"] == "gemini"
    assert findings[0]["ai_model"] == "primary-model"


def test_persistently_overloaded_model_falls_back_to_next_model(gemini):
    findings, calls, _, _ = gemini([server_error()] * 3 + [ok_response()])
    assert calls == ["primary-model"] * 3 + ["fallback-model"]
    assert findings[0]["detection_source"] == "gemini"
    assert findings[0]["ai_model"] == "fallback-model"


def test_rate_limit_is_retried(gemini):
    findings, calls, _, _ = gemini([client_error(429, "RESOURCE_EXHAUSTED"), ok_response()])
    assert calls == ["primary-model", "primary-model"]
    assert findings[0]["ai_model"] == "primary-model"


def test_retired_model_goes_straight_to_the_next_model(gemini):
    findings, calls, sleeps, _ = gemini([client_error(404, "NOT_FOUND"), ok_response()])
    assert calls == ["primary-model", "fallback-model"]
    assert sleeps == []
    assert findings[0]["ai_model"] == "fallback-model"


def test_timeout_moves_to_the_next_model_without_retrying(gemini):
    findings, calls, sleeps, _ = gemini([ConnectTimeout("handshake timed out"), ok_response()])
    assert calls == ["primary-model", "fallback-model"]
    assert sleeps == []


def test_bad_api_key_stops_and_rule_engine_is_labelled(gemini):
    findings, calls, _, _ = gemini([client_error(403, "PERMISSION_DENIED")])
    assert calls == ["primary-model"], "a rejected key fails on every model; don't keep calling"
    assert findings and all(f["detection_source"] == "rule_engine" for f in findings)


def test_all_models_failing_falls_back_to_labelled_rule_engine(gemini):
    findings, calls, _, _ = gemini([server_error()] * 6)
    assert calls == ["primary-model"] * 3 + ["fallback-model"] * 3
    assert findings and all(f["detection_source"] == "rule_engine" for f in findings)


def test_unusable_json_tries_the_next_model(gemini):
    bad = MagicMock()
    bad.text = "not json"
    findings, calls, _, _ = gemini([bad, ok_response()])
    assert calls == ["primary-model", "fallback-model"]
    assert findings[0]["ai_model"] == "fallback-model"


def test_bare_json_list_is_accepted(gemini):
    bare = MagicMock()
    bare.text = json.dumps([FINDING])
    findings, _, _, _ = gemini([bare])
    assert findings[0]["detection_source"] == "gemini"


def test_timeout_is_passed_in_milliseconds(gemini):
    # R-38: HttpOptions(timeout=15.0) meant 15 ms, so every real Gemini call timed out at once.
    _, _, _, client_kwargs = gemini([ok_response()])
    assert client_kwargs["http_options"].timeout == 60_000
    assert gemini.configs[0].http_options.timeout == 60_000


def test_deadline_exceeded_moves_to_the_next_model_without_retrying(gemini):
    # Seen live: gemini-3.8-flash answered 504 after ~60 s, three times in a row (192 s in total).
    findings, calls, sleeps, _ = gemini([server_error(504, "DEADLINE_EXCEEDED"), ok_response()])
    assert calls == ["primary-model", "fallback-model"]
    assert sleeps == []
    assert findings[0]["ai_model"] == "fallback-model"


def test_total_time_budget_stops_retrying_and_shortens_the_last_attempt(gemini):
    # Each call takes 60 s of a 100 s budget: the second attempt gets only the 40 s left,
    # then the chain stops and the rule engine runs, labelled as such.
    findings, calls, _, _ = gemini([server_error(), server_error()], seconds_per_call=60.0)
    assert calls == ["primary-model", "primary-model"]
    assert gemini.configs[1].http_options.timeout == 40_000  # 100 s budget - 60 s used (fake sleep takes no time)
    assert findings and all(f["detection_source"] == "rule_engine" for f in findings)


def test_model_chain_has_no_duplicates(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_MODEL", "a")
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", " b, a ,, c ")
    assert gemini_model_chain() == ["a", "b", "c"]
    assert gemini_model_chain("c") == ["c", "b", "a"]


def test_error_classification():
    assert classify_gemini_error(server_error(503)) == "retry"
    assert classify_gemini_error(server_error(500, "INTERNAL")) == "retry"
    assert classify_gemini_error(server_error(504, "DEADLINE_EXCEEDED")) == "next_model"
    assert classify_gemini_error(client_error(429, "RESOURCE_EXHAUSTED")) == "retry"
    assert classify_gemini_error(client_error(404, "NOT_FOUND")) == "next_model"
    assert classify_gemini_error(client_error(400, "INVALID_ARGUMENT")) == "next_model"
    assert classify_gemini_error(client_error(401, "UNAUTHENTICATED")) == "stop"
    assert classify_gemini_error(client_error(403, "PERMISSION_DENIED")) == "stop"
    assert classify_gemini_error(ConnectTimeout()) == "next_model"
