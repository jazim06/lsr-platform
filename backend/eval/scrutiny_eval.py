"""
Scrutiny evaluation (P1-22). Runs each engine on the fictional case files in eval/scrutiny_cases/
and scores the findings against each case's answer key:

- code items:      what the code checks must find (cited deeds, power of attorney, missing EC...)
- judgement items: what only an AI or a person can find (a witness at the agent's address,
                   a subsisting mortgage, a survey number that differs between deed and patta...)
- false flags:     findings that must not appear (a "no encumbrance" covenant read as a charge,
                   "title is clear", another state's terms)
- AI quotes:       whether the AI's evidence quotes are really in the documents, and how many
                   AI flags the grounding check dropped as invented

Fictional cases only: every case file must say "fictional": true, and the runner refuses any
other file. Never put client documents here (CLAUDE.md rule 6). NVIDIA's free API allows test
data only; its terms forbid confidential or personal data.

From backend/ with the venv active:

  python -m eval.scrutiny_eval                                   # rules only (AI off)
  python -m eval.scrutiny_eval --engines rules,gemini            # GEMINI_API_KEY in backend/.env
  python -m eval.scrutiny_eval --engines nemotron,nemotron-lightning,gemma-12b   # NVIDIA_API_KEY in backend/.env
  python -m eval.scrutiny_eval --engines openai --base-url http://localhost:11434/v1 --model gemma3:12b
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from contextlib import ExitStack, contextmanager
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.services.ai_scrutiny_service import AiScrutinyService  # noqa: E402

CASES_DIR = Path(__file__).resolve().parent / "scrutiny_cases"
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NO_THINKING = {"chat_template_kwargs": {"enable_thinking": False}}

# name -> how to run it. Open models on NVIDIA's API catalog use NVIDIA_API_KEY (environment or backend/.env).
ENGINES: Dict[str, Dict[str, Any]] = {
    "rules": {"provider": None, "about": "code checks and rule engine only (AI off)"},
    "gemini": {"provider": "gemini", "about": "Gemini API (GEMINI_API_KEY, GEMINI_MODEL then fallbacks)"},
    "vertex": {"provider": "vertex", "about": "Gemini on Vertex AI (VERTEX_PROJECT, VERTEX_LOCATION)"},
    "nemotron": {"provider": "openai_compatible", "base_url": NVIDIA_BASE_URL, "key_env": "NVIDIA_API_KEY",
                 "model": "nvidia/nemotron-3.5-super-vl-120b-a12b", "extra": NO_THINKING,
                 "about": "Nemotron 3.5 Super VL 120B-A12B on NVIDIA's API, reasoning off"},
    "nemotron-think": {"provider": "openai_compatible", "base_url": NVIDIA_BASE_URL, "key_env": "NVIDIA_API_KEY",
                       "model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
                       "extra": {"chat_template_kwargs": {"enable_thinking": True}},
                       "about": "the same, reasoning on"},
    "nemotron-lightning": {"provider": "openai_compatible", "base_url": NVIDIA_BASE_URL, "key_env": "NVIDIA_API_KEY",
                           "model": "nvidia/nemotron-3.5-lightning-30b-a3b", "extra": NO_THINKING,
                           "about": "Nemotron 3.5 Lightning 30B-A3B (small), reasoning off"},
    "gemma-12b": {"provider": "openai_compatible", "base_url": NVIDIA_BASE_URL, "key_env": "NVIDIA_API_KEY",
                  "model": "google/gemma-3-12b-it", "about": "Gemma 3 12B (small, multilingual)"},
    "openai": {"provider": "openai_compatible", "about": "any OpenAI-compatible server: --base-url, --model"},
}

# False flags checked on every case.
GLOBAL_FORBIDDEN = [
    {"id": "title-called-clear", "what": "States the title is clear, marketable or verified (ADR-0001)",
     "all": [r"\b(title|property)\s+(is|stands|appears\s+to\s+be)\s+(clear|marketable|verified)\b"]},
    {"id": "other-state-terms", "what": "Uses another state's terms (khata, RTC, pahani, BBMP)",
     "all": [r"\b(khata|RTC|pahani|BBMP)\b"]},
]
AI_SOURCES = ("gemini", "other_ai")


# ---------------------------------------------------------------- cases

def load_cases(folder: Path = CASES_DIR) -> List[Dict[str, Any]]:
    cases = []
    for path in sorted(folder.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("fictional") is not True:
            raise SystemExit(f"{path.name} is not marked \"fictional\": true. Only fictional cases may be used here.")
        for d in data["documents"]:
            d.setdefault("doc_date", None)
            d.setdefault("registration_number", None)
            d["pages"] = [{"page_number": i + 1, "raw_text": text, "ocr_engine": "text_layer"}
                          for i, text in enumerate(d["pages"])]
        cases.append(data)
    return cases


def finding_text(f: Dict[str, Any]) -> str:
    return " ".join(str(f.get(k) or "") for k in ("title", "description", "suggested_query_text", "evidence_snippet"))


def item_matches(item: Dict[str, Any], f: Dict[str, Any]) -> bool:
    if item.get("categories") and f.get("category") not in item["categories"]:
        return False
    if item.get("severity") and f.get("severity") not in item["severity"]:
        return False
    text = finding_text(f)
    if any(not re.search(p, text, re.IGNORECASE) for p in item.get("all", [])):
        return False
    if item.get("any") and not any(re.search(p, text, re.IGNORECASE) for p in item["any"]):
        return False
    return True


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


# ---------------------------------------------------------------- engines

def _dotenv_value(name: str) -> str:
    if os.environ.get(name):
        return os.environ[name].strip()
    try:
        from dotenv import dotenv_values
        return (dotenv_values(BACKEND_DIR / ".env").get(name) or "").strip()
    except Exception:
        return ""


def engine_setup_problem(name: str, opts: argparse.Namespace) -> Optional[str]:
    spec = ENGINES[name]
    if spec.get("key_env") and not _dotenv_value(spec["key_env"]):
        return f"set {spec['key_env']} in backend/.env (from build.nvidia.com) to run '{name}'"
    if name == "openai" and not (opts.base_url or settings.OPENAI_COMPAT_BASE_URL):
        return "give --base-url and --model (or OPENAI_COMPAT_* in backend/.env) to run 'openai'"
    if name == "gemini" and not (settings.GEMINI_API_KEY or "").strip():
        return "set GEMINI_API_KEY in backend/.env to run 'gemini'"
    if name == "vertex" and not settings.VERTEX_PROJECT.strip():
        return "set VERTEX_PROJECT (and Google Cloud credentials) to run 'vertex'"
    return None


@contextmanager
def engine_settings(name: str, opts: argparse.Namespace) -> Iterator[None]:
    spec = ENGINES[name]
    values: Dict[str, Any] = {
        "APP_ENV": "development",
        "GEMINI_TIMEOUT_SECONDS": opts.timeout,
        "GEMINI_TOTAL_BUDGET_SECONDS": opts.budget,
    }
    if spec["provider"] is None:
        values.update(AI_PROVIDER="gemini", GEMINI_API_KEY="")
    elif spec["provider"] in ("gemini", "vertex"):
        values["AI_PROVIDER"] = spec["provider"]
        if opts.gemini_model:
            values.update(GEMINI_MODEL=opts.gemini_model, GEMINI_FALLBACK_MODELS="")
    else:
        values.update(
            AI_PROVIDER="openai_compatible",
            OPENAI_COMPAT_BASE_URL=opts.base_url or spec.get("base_url") or settings.OPENAI_COMPAT_BASE_URL,
            OPENAI_COMPAT_MODEL=(opts.model if name == "openai" and opts.model else spec.get("model"))
            or settings.OPENAI_COMPAT_MODEL,
            OPENAI_COMPAT_FALLBACK_MODELS="",
            OPENAI_COMPAT_JSON_MODE=opts.json_mode or settings.OPENAI_COMPAT_JSON_MODE,
            OPENAI_COMPAT_EXTRA_BODY=json.dumps(spec["extra"]) if spec.get("extra") else settings.OPENAI_COMPAT_EXTRA_BODY,
        )
        if spec.get("key_env"):
            values["OPENAI_COMPAT_API_KEY"] = _dotenv_value(spec["key_env"])
        elif opts.api_key_env:
            values["OPENAI_COMPAT_API_KEY"] = _dotenv_value(opts.api_key_env)
    with ExitStack() as stack:
        for key, value in values.items():
            stack.enter_context(patch.object(settings, key, value))
        yield


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.messages: List[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def run_case(name: str, case: Dict[str, Any], opts: argparse.Namespace) -> Dict[str, Any]:
    """Runs one engine on one case and scores it."""
    dropped: List[str] = []
    original = AiScrutinyService._verify_and_ground_finding

    def counting(finding, docs):
        kept = original(finding, docs)
        if kept is None:
            dropped.append(finding.get("title") or "")
        return kept

    capture = _Capture()
    log = logging.getLogger("app.services.ai_scrutiny_service")
    log.addHandler(capture)
    old_level, old_propagate = log.level, log.propagate
    log.setLevel(logging.INFO)
    log.propagate = False  # the report says what happened; the log lines are not printed
    started = time.monotonic()
    try:
        with engine_settings(name, opts), patch.object(AiScrutinyService, "_verify_and_ground_finding", staticmethod(counting)):
            findings = AiScrutinyService.analyze_case_documents(case["case"], case["documents"])
    finally:
        log.removeHandler(capture)
        log.setLevel(old_level)
        log.propagate = old_propagate
    seconds = time.monotonic() - started
    return score(case, findings, dropped, capture.messages, seconds, ai_expected=ENGINES[name]["provider"] is not None)


def score(case: Dict[str, Any], findings: List[Dict[str, Any]], dropped: List[str], messages: List[str],
          seconds: float, ai_expected: bool) -> Dict[str, Any]:
    pages = [_norm(p["raw_text"]) for d in case["documents"] for p in d["pages"]]
    ai = [f for f in findings if f.get("detection_source") in AI_SOURCES]
    items = []
    for item in case["expected"]:
        matches = [f for f in findings if item_matches(item, f)]
        items.append({
            "id": item["id"], "kind": item["kind"], "what": item["what"],
            "by_code": any(f.get("detection_source") == "rule_engine" for f in matches),
            "by_ai": any(f.get("detection_source") in AI_SOURCES for f in matches),
            "titles": [f["title"] for f in matches],
        })
    false_flags = [{"id": item["id"], "what": item["what"], "titles": [f["title"] for f in hits]}
                   for item in case.get("forbidden", []) + GLOBAL_FORBIDDEN
                   for hits in [[f for f in findings if item_matches(item, f)]] if hits]
    matched_any = {id(f) for item in case["expected"] for f in findings if item_matches(item, f)}
    quoted = [f for f in ai if (f.get("evidence_snippet") or "").strip()]
    exact = [f for f in quoted if any(_norm(f["evidence_snippet"]) in p for p in pages)]
    answered = [m for m in messages if "answered with model" in m]
    problems = [m.split("] ", 1)[-1] for m in messages if "AI not run" in m or "unavailable" in m or "rejected" in m
                or "unusable JSON" in m or "empty response" in m or "budget used up" in m or "call error" in m]
    model = next((f.get("ai_model") for f in ai if f.get("ai_model")), None)
    if not model and answered:
        found = re.search(r"model '([^']+)'", answered[-1])
        model = found.group(1) if found else None
    return {
        "case": case["id"], "seconds": round(seconds, 1),
        "ai_expected": ai_expected, "ai_answered": bool(answered), "ai_model": model,
        "ai_problem": None if answered or not ai_expected else (problems[-1] if problems else "no AI answer"),
        "items": items, "false_flags": false_flags,
        "ai_flags": len(ai), "ai_unmatched": [f["title"] for f in ai if id(f) not in matched_any],
        "ai_quotes": len(quoted), "ai_quotes_exact": len(exact), "ai_dropped": dropped,
        "warnings_or_critical": [f["title"] for f in findings if f.get("severity") in ("critical", "warning")],
        "findings": [{k: f.get(k) for k in ("title", "category", "severity", "detection_source", "ai_model",
                                            "page_number", "evidence_snippet", "suggested_query_text")} for f in findings],
    }


# ---------------------------------------------------------------- report

def _cell(item: Dict[str, Any]) -> str:
    who = [w for w, hit in (("code", item["by_code"]), ("AI", item["by_ai"])) if hit]
    return "✅ " + " + ".join(who) if who else "—"


def report(results: Dict[str, List[Dict[str, Any]]], cases: List[Dict[str, Any]]) -> str:
    out = [f"## Scrutiny evaluation, {date.today():%Y-%m-%d}", "",
           f"Fictional cases: {len(cases)} ({', '.join(c['id'] for c in cases)}).", "",
           "| Engine | Model | Code items | Judgement items | False flags | Warnings on the clean file | AI flags not in the key | AI quotes exact | AI flags dropped as ungrounded | Seconds |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    clean_ids = {c["id"] for c in cases if not c["expected"]}
    for name, rows in results.items():
        code = [i for r in rows for i in r["items"] if i["kind"] == "code"]
        judge = [i for r in rows for i in r["items"] if i["kind"] == "judgement"]
        models = sorted({r["ai_model"] for r in rows if r["ai_model"]})
        failed = [r for r in rows if r["ai_problem"]]
        model_txt = ", ".join(models) or ("—" if not rows[0]["ai_expected"] else "no answer")
        if failed and models:
            model_txt += f" ({len(failed)} case(s) without an AI answer)"
        out.append("| {} | {} | {}/{} | {}/{} | {} | {} | {} | {} | {} | {} |".format(
            name, model_txt,
            sum(1 for i in code if i["by_code"] or i["by_ai"]), len(code),
            sum(1 for i in judge if i["by_code"] or i["by_ai"]), len(judge),
            sum(len(r["false_flags"]) for r in rows),
            sum(len(r["warnings_or_critical"]) for r in rows if r["case"] in clean_ids),
            sum(len(r["ai_unmatched"]) for r in rows),
            f"{sum(r['ai_quotes_exact'] for r in rows)}/{sum(r['ai_quotes'] for r in rows)}" if rows[0]["ai_expected"] else "—",
            sum(len(r["ai_dropped"]) for r in rows) if rows[0]["ai_expected"] else "—",
            round(sum(r["seconds"] for r in rows), 1)))
    names = list(results)
    for case in cases:
        rows = {n: next(r for r in results[n] if r["case"] == case["id"]) for n in names}
        out += ["", f"### {case['id']}", "", case["summary"], ""]
        if case["expected"]:
            out += ["| Expected | Kind | " + " | ".join(names) + " |", "|---|---|" + "---|" * len(names)]
            for idx, item in enumerate(case["expected"]):
                out.append(f"| {item['what']} | {item['kind']} | "
                           + " | ".join(_cell(rows[n]["items"][idx]) for n in names) + " |")
        for n in names:
            r = rows[n]
            notes = []
            if r["ai_problem"]:
                notes.append(f"AI did not answer: {r['ai_problem']}")
            for ff in r["false_flags"]:
                notes.append(f"**False flag**: {ff['what']} ({'; '.join(ff['titles'])})")
            if case["id"] in clean_ids and r["warnings_or_critical"]:
                notes.append("Warnings/critical on the clean file: " + "; ".join(r["warnings_or_critical"]))
            if r["ai_unmatched"]:
                notes.append("AI flags not in the answer key (check by hand): " + "; ".join(r["ai_unmatched"]))
            if r["ai_dropped"]:
                notes.append("AI flags dropped as ungrounded: " + "; ".join(r["ai_dropped"]))
            if notes:
                out += ["", f"**{n}**", *[f"- {x}" for x in notes]]
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engines", default="rules", help=f"comma-separated: {', '.join(ENGINES)}")
    ap.add_argument("--cases", default="", help="comma-separated case ids (default: all)")
    ap.add_argument("--gemini-model", help="pin one Gemini model, no fallback (default: GEMINI_MODEL, then the fallbacks)")
    ap.add_argument("--base-url", help="for 'openai': the server's /v1 URL, e.g. http://localhost:11434/v1")
    ap.add_argument("--model", help="for 'openai': the model name on that server")
    ap.add_argument("--api-key-env", help="for 'openai': environment variable (or backend/.env entry) holding its key")
    ap.add_argument("--json-mode", choices=["json_schema", "json_object", "none"],
                    help="how the JSON answer is requested from OpenAI-compatible servers (default: json_schema)")
    ap.add_argument("--timeout", type=float, default=180.0, help="seconds per AI request")
    ap.add_argument("--budget", type=float, default=400.0, help="seconds for all attempts on one case")
    ap.add_argument("--report", type=Path, help="also write the markdown report to this file")
    ap.add_argument("--json-out", type=Path, help="write every finding, per engine and case, to this JSON file")
    opts = ap.parse_args(argv)

    logging.basicConfig(level=logging.ERROR)
    cases = load_cases()
    if opts.cases:
        wanted = {c.strip() for c in opts.cases.split(",")}
        cases = [c for c in cases if c["id"] in wanted]
    names = [n.strip() for n in opts.engines.split(",") if n.strip()]
    unknown = [n for n in names if n not in ENGINES]
    if unknown:
        ap.error(f"unknown engine(s): {', '.join(unknown)}. Known: {', '.join(ENGINES)}")

    results: Dict[str, List[Dict[str, Any]]] = {}
    for name in names:
        problem = engine_setup_problem(name, opts)
        if problem:
            print(f"Skipping {name}: {problem}", file=sys.stderr)
            continue
        print(f"Running {name} ({ENGINES[name]['about']}) on {len(cases)} case(s)...", file=sys.stderr)
        results[name] = [run_case(name, case, opts) for case in cases]
    if not results:
        return 1
    text = report(results, cases)
    print(text)
    if opts.report:
        opts.report.write_text(text, encoding="utf-8")
    if opts.json_out:
        opts.json_out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
