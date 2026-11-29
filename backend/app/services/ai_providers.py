"""
AI providers for scrutiny (P1-21). Which service answers the scrutiny prompt is a setting:

- ``gemini``: Gemini API with an API key.
- ``vertex``: the same Gemini models through Google Cloud Vertex AI, in a chosen region.
- ``openai_compatible``: any OpenAI-style chat completions API: NVIDIA's API catalog, Ollama,
  vLLM, llama.cpp. Open models (Nemotron, Gemma, Qwen...) run through this one.

The call policy (retries, model fallback, time budget) and the grounding of findings live in
``ai_scrutiny_service`` and are the same for every provider. This module holds the settings
checks and the OpenAI-compatible HTTP call.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

from app.core.config import settings

PROVIDERS = ("gemini", "vertex", "openai_compatible")

# Hosted endpoints whose terms allow testing only. NVIDIA API Trial Terms of Service: "limited trial
# purposes only and without use of the API Service or Generated Content in production", and no
# "confidential information ... personal data". Production refuses them (fail closed, ADR-0003).
TRIAL_ONLY_HOSTS = {"integrate.api.nvidia.com": "NVIDIA's free API trial"}

_post = httpx.post  # patched in tests


class AiHttpError(Exception):
    """An HTTP error from an AI service; ``code`` drives the retry policy like google-genai errors."""

    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def provider() -> str:
    return (settings.AI_PROVIDER or "gemini").strip().lower()


def detection_source() -> str:
    """The label stored on AI findings: what actually produced them (P0-04)."""
    return "other_ai" if provider() == "openai_compatible" else "gemini"


def trial_service() -> Optional[str]:
    """Name of the trial-only service OPENAI_COMPAT_BASE_URL points to, if any."""
    host = (urlparse(settings.OPENAI_COMPAT_BASE_URL.strip()).hostname or "").lower()
    return TRIAL_ONLY_HOSTS.get(host)


def extra_body() -> Dict[str, Any]:
    raw = (settings.OPENAI_COMPAT_EXTRA_BODY or "").strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as err:
        raise ValueError(f"OPENAI_COMPAT_EXTRA_BODY is not valid JSON ({err.msg})") from None
    if not isinstance(value, dict):
        raise ValueError("OPENAI_COMPAT_EXTRA_BODY must be a JSON object")
    return value


def _misconfiguration() -> Optional[str]:
    """Settings that are wrong, not merely missing. Production refuses to start with these."""
    p = provider()
    if p not in PROVIDERS:
        return f"AI_PROVIDER '{settings.AI_PROVIDER}' is not one of {', '.join(PROVIDERS)}"
    if p == "openai_compatible":
        try:
            extra_body()
        except ValueError as err:
            return str(err)
        if settings.OPENAI_COMPAT_JSON_MODE.strip().lower() not in ("json_schema", "json_object", "none"):
            return "OPENAI_COMPAT_JSON_MODE must be json_schema, json_object or none"
        trial = trial_service()
        if trial and settings.is_production:
            return (f"OPENAI_COMPAT_BASE_URL points to {trial}, whose terms allow testing only: "
                    "no production use and no confidential or personal data")
    return None


def config_problem() -> Optional[str]:
    """Why the AI cannot run with the current settings, or None. Scrutiny then runs the code checks only."""
    wrong = _misconfiguration()
    if wrong:
        return wrong
    p = provider()
    if p == "gemini":
        key = (settings.GEMINI_API_KEY or "").strip()
        if not key or "placeholder" in key:
            return "GEMINI_API_KEY is not set"
    elif p == "vertex":
        if not settings.VERTEX_PROJECT.strip():
            return "VERTEX_PROJECT is not set"
    elif p == "openai_compatible":
        if not settings.OPENAI_COMPAT_BASE_URL.strip():
            return "OPENAI_COMPAT_BASE_URL is not set"
        if not settings.OPENAI_COMPAT_MODEL.strip():
            return "OPENAI_COMPAT_MODEL is not set"
    return None


def production_blocker() -> Optional[str]:
    """A misconfigured AI provider stops a production backend at startup (fail closed, ADR-0003).
    A provider that is simply not set up yet does not: scrutiny then shows "rule checks only"."""
    return _misconfiguration() if settings.is_production else None


def _chain(primary: str, fallbacks: str) -> List[str]:
    chain: List[str] = []
    for name in [primary, *fallbacks.split(",")]:
        name = name.strip()
        if name and name not in chain:
            chain.append(name)
    return chain


def openai_model_chain(primary: Optional[str] = None) -> List[str]:
    return _chain(primary or settings.OPENAI_COMPAT_MODEL, settings.OPENAI_COMPAT_FALLBACK_MODELS)


def describe() -> str:
    """Provider and models for the startup log. Never includes a key."""
    p = provider()
    if p == "openai_compatible":
        host = urlparse(settings.OPENAI_COMPAT_BASE_URL.strip()).hostname or "?"
        return f"openai_compatible at {host}, models {', '.join(openai_model_chain()) or '?'}"
    models = ", ".join(_chain(settings.GEMINI_MODEL, settings.GEMINI_FALLBACK_MODELS))
    if p == "vertex":
        return f"vertex (project {settings.VERTEX_PROJECT}, region {settings.VERTEX_LOCATION}), models {models}"
    return f"gemini API, models {models}"


def findings_json_schema(categories: List[str]) -> Dict[str, Any]:
    """The findings schema as plain JSON Schema with no references, which most servers accept."""
    item = {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "category": {"type": "string", "enum": list(categories)},
            "severity": {"type": "string", "enum": ["critical", "warning", "info"]},
            "description": {"type": "string"},
            "source_doc_name": {"type": "string"},
            "page_number": {"type": "integer"},
            "evidence_snippet": {"type": "string"},
            "suggested_query_text": {"type": "string"},
        },
        "required": ["title", "category", "severity", "description", "source_doc_name", "page_number",
                     "evidence_snippet", "suggested_query_text"],
        "additionalProperties": False,
    }
    return {"type": "object", "properties": {"findings": {"type": "array", "items": item}},
            "required": ["findings"], "additionalProperties": False}


_THINK = re.compile(r"<think>.*?</think>", re.IGNORECASE | re.DOTALL)
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)


def extract_json(text: str) -> str:
    """The JSON part of a chat answer: without a reasoning model's <think> block or markdown fences."""
    t = _THINK.sub("", text or "").strip()
    if t.lower().startswith("<think>"):
        return ""  # the answer was cut off inside the reasoning
    fence = _FENCE.search(t)
    if fence:
        t = fence.group(1).strip()
    if t[:1] in ("{", "["):
        return t
    starts = [i for i in (t.find("{"), t.find("[")) if i >= 0]
    end = max(t.rfind("}"), t.rfind("]"))
    return t[min(starts):end + 1] if starts and end > min(starts) else t


def chat_completions_url() -> str:
    base = settings.OPENAI_COMPAT_BASE_URL.strip().rstrip("/")
    return base if base.endswith("/chat/completions") else base + "/chat/completions"


def _error_summary(resp: Any) -> str:
    # An error body can echo the request, i.e. document text, so production logs only the status (CLAUDE.md rule 6).
    summary = f"HTTP {resp.status_code}"
    if not settings.is_production:
        body = re.sub(r"\s+", " ", str(getattr(resp, "text", "") or ""))[:200]
        if body:
            summary += f": {body}"
    return summary


def openai_compatible_generate(model: str, system_prompt: str, user_prompt: str,
                               timeout_seconds: float, schema: Dict[str, Any]) -> str:
    """One chat completions request. Returns the JSON text of the answer ('' if there is none)."""
    body: Dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
        "temperature": 0.1,
    }
    mode = (settings.OPENAI_COMPAT_JSON_MODE or "json_schema").strip().lower()
    if mode == "json_schema":
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "scrutiny_findings", "schema": schema, "strict": True}}
    elif mode == "json_object":
        body["response_format"] = {"type": "json_object"}
    body.update(extra_body())

    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    key = (settings.OPENAI_COMPAT_API_KEY or "").strip()
    if key:
        headers["Authorization"] = f"Bearer {key}"
    resp = _post(chat_completions_url(), json=body, headers=headers, timeout=max(1.0, float(timeout_seconds)))
    if resp.status_code >= 400:
        raise AiHttpError(resp.status_code, _error_summary(resp))
    try:
        content = resp.json()["choices"][0]["message"].get("content")
    except (KeyError, IndexError, TypeError, AttributeError, ValueError):
        raise ValueError("the response has no answer (choices[0].message.content)") from None
    if isinstance(content, list):  # content given as parts
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return extract_json(content) if content else ""
