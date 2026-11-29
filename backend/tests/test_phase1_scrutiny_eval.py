"""P1-22: scrutiny evaluation set (fictional cases with answer keys) and its runner."""
import argparse
import json
import re

import pytest

from app.services import ai_providers
from eval import scrutiny_eval as ev

CASES = ev.load_cases()


def opts(**kw):
    base = dict(engines="rules", cases="", gemini_model=None, base_url=None, model=None, api_key_env=None,
                json_mode=None, timeout=30.0, budget=60.0)
    base.update(kw)
    return argparse.Namespace(**base)


def test_cases_are_fictional_and_well_formed():
    assert len(CASES) >= 4
    assert len({c["id"] for c in CASES}) == len(CASES)
    assert any(not c["expected"] for c in CASES), "a clean file measures false flags"
    for c in CASES:
        assert c["fictional"] is True and c["documents"] and "every name" in c["summary"].lower()
        for item in c["expected"] + c.get("forbidden", []):
            assert item["id"] and item["what"]
            assert any(item.get(k) for k in ("all", "any", "categories", "severity")), item["id"]
            for pattern in item.get("all", []) + item.get("any", []):
                re.compile(pattern)
        assert all(i["kind"] in ("code", "judgement") for i in c["expected"])


def test_cases_use_tamil_nadu_terms_only():
    text = json.dumps(CASES, ensure_ascii=False)
    assert not re.search(r"\b(khata|RTC|pahani|BBMP|Bangalore|Bengaluru)\b", text, re.IGNORECASE)


def test_a_case_not_marked_fictional_is_refused(tmp_path):
    (tmp_path / "real.json").write_text(json.dumps({"id": "x", "documents": [], "expected": []}))
    with pytest.raises(SystemExit, match="fictional"):
        ev.load_cases(tmp_path)


def test_matcher():
    item = {"all": ["witness"], "any": ["agent", "same address"], "categories": ["Name Variation / Identity"]}
    hit = {"title": "Witness lives at the agent's address", "category": "Name Variation / Identity"}
    assert ev.item_matches(item, hit)
    assert not ev.item_matches(item, dict(hit, category="Other Observation"))
    assert not ev.item_matches(item, dict(hit, title="Witness signature missing"))


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_code_checks_find_every_code_item_without_false_flags(case):
    """Regression for the code checks (P1-12, P1-18, P1-22): AI off, every 'code' item is found."""
    result = ev.run_case("rules", case, opts())
    missed = [i["what"] for i in result["items"] if i["kind"] == "code" and not i["by_code"]]
    assert not missed, missed
    assert not result["false_flags"], result["false_flags"]
    if not case["expected"]:
        assert not result["warnings_or_critical"], result["warnings_or_critical"]


def test_ai_engine_is_scored_with_its_quotes_and_dropped_flags(monkeypatch):
    case = next(c for c in CASES if c["id"] == "flat-poa-cash")
    witness = {
        "title": "Witness resides at the power agent's address", "category": "Name Variation / Identity",
        "severity": "warning", "description": "Witness 1 gives the same address as the power agent.",
        "source_doc_name": "sale_deed.pdf", "page_number": 5,
        "evidence_snippet": "Mr. G. Saravanan, son of Mr. Ganesan, No. 7, Second Cross Street, Ashok Nagar",
        "suggested_query_text": "Please explain the witness's relationship with the power agent.",
    }
    invented = dict(witness, title="Boundary differs from the parent deed", category="Boundary Mismatch",
                    evidence_snippet="the northern boundary belongs to Mr. Natesan as per the 1988 deed")

    class Resp:
        status_code = 200
        text = ""

        def json(self):
            return {"choices": [{"message": {"content": json.dumps({"findings": [witness, invented]})}}]}

    calls = []
    monkeypatch.setattr(ai_providers, "_post", lambda url, **kw: calls.append(url) or Resp())
    result = ev.run_case("openai", case, opts(base_url="http://localhost:9/v1", model="test-model"))
    assert calls == ["http://localhost:9/v1/chat/completions"]
    assert result["ai_answered"] and result["ai_model"] == "test-model"
    witness_item = next(i for i in result["items"] if i["id"] == "witness-agent-address")
    assert witness_item["by_ai"] and not witness_item["by_code"]
    assert result["ai_dropped"] == ["Boundary differs from the parent deed"], "an invented quote is dropped and counted"
    assert (result["ai_quotes"], result["ai_quotes_exact"]) == (1, 1)
    assert "| openai | test-model |" in ev.report({"openai": [result]}, [case])


def test_nvidia_engines_need_their_key(monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.setattr(ev, "_dotenv_value", lambda name: "")
    assert "NVIDIA_API_KEY" in ev.engine_setup_problem("nemotron", opts())
