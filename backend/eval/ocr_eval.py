"""
OCR evaluation harness (Phase 1, task P1-02).

Runs each OCR engine over the sample images and scores it against the answer keys in
eval/ground_truth/. Sample images are kept OUTSIDE the repo (see eval/README.md).

Score per document:
  - term recall: share of answer-key terms found in the OCR text (whitespace-insensitive),
    split into Tamil terms and Latin/number terms;
  - EC period: whether the backend's EC-period parser reads the expected period from the text.

Usage, from backend/ with the venv active:
  python -m eval.ocr_eval --samples <dir> [--tessdata <dir>] [--engines rapidocr,tesseract]
                          [--text-out <dir>] [--report <file.md>]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional

GROUND_TRUTH_DIR = Path(__file__).resolve().parent / "ground_truth"
TAMIL_CHAR = re.compile(r"[஀-௿]")
INVISIBLE = re.compile(r"[\s​‌‍﻿]+")


def normalise(text: str) -> str:
    """NFC, then drop all whitespace and zero-width characters (OCR spacing is not scored)."""
    return INVISIBLE.sub("", unicodedata.normalize("NFC", text or ""))


# ---------------------------------------------------------------- engines
def rapidocr_engine(image_path: Path, _opts: argparse.Namespace) -> str:
    """RapidOCR alone (the pre-P1-04 production OCR; no Tamil model)."""
    import pymupdf
    from app.services import ocr_service
    pdf = pymupdf.open("pdf", pymupdf.open(image_path).convert_to_pdf())
    return ocr_service.rapidocr_page(pdf[0])


def production_engine(image_path: Path, opts: argparse.Namespace) -> str:
    """The full app pipeline (pdf_service: text layer, else the configured OCR engines)."""
    from app.core.config import settings
    from app.services.pdf_service import pdf_service
    if opts.tessdata:
        settings.TESSDATA_DIR = str(opts.tessdata)
    _n, pages, _meta = pdf_service.extract_pages_and_metadata(image_path.read_bytes())
    return "\n".join(p.get("raw_text", "") for p in pages)


def tesseract_engine(image_path: Path, opts: argparse.Namespace) -> str:
    """The production Tesseract path (app/services/ocr_service.tesseract_page)."""
    import pymupdf
    from app.core.config import settings
    from app.services import ocr_service
    if opts.tessdata:
        settings.TESSDATA_DIR = str(opts.tessdata)
    if not ocr_service.tessdata_dir():
        raise SystemExit("Tesseract language files not found: pass --tessdata or set TESSDATA_DIR")
    settings.OCR_TESSERACT_LANGS = opts.tesseract_lang
    img = pymupdf.open(image_path)
    pdf = pymupdf.open("pdf", img.convert_to_pdf())
    return ocr_service.tesseract_page(pdf[0])


GEMINI_OCR_PROMPT = """Transcribe all text in this document image exactly as printed, in reading order.
- Keep the original language and script: Tamil stays Tamil, English stays English. Do not translate.
- Keep numbers, dates and punctuation exactly as printed.
- For tables, write one row per line with cells separated by " | ".
- Where text is blurred, cut off or unreadable, write [unclear]. Never guess or fill in missing text.
- Output only the transcription, with no commentary."""

GEMINI_USED: Dict[str, str] = {}  # sample stem -> model that answered


def gemini_engine(image_path: Path, opts: argparse.Namespace) -> str:
    """Gemini vision. Sends the image to Google: run only on samples cleared for that (P1-09)."""
    from google import genai
    from google.genai import types
    from app.core.config import settings
    from app.services.ai_scrutiny_service import classify_gemini_error, gemini_model_chain

    key = (settings.GEMINI_API_KEY or "").strip()
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set in backend/.env")
    mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}.get(image_path.suffix.lower())
    if not mime:
        raise ValueError(f"unsupported image type for gemini: {image_path.suffix}")
    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=int(opts.gemini_timeout * 1000)))
    contents = [types.Part.from_bytes(data=image_path.read_bytes(), mime_type=mime), GEMINI_OCR_PROMPT]
    models = [opts.gemini_model] if opts.gemini_model else gemini_model_chain()
    last_err: Optional[Exception] = None
    for model in models:
        for attempt in range(3):
            try:
                resp = client.models.generate_content(model=model, contents=contents,
                                                      config=types.GenerateContentConfig(temperature=0.0))
                GEMINI_USED[image_path.stem] = model
                return resp.text or ""
            except Exception as err:  # noqa: BLE001 - classified below
                last_err, action = err, classify_gemini_error(err)
                if action == "retry" and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                if action == "stop":
                    raise
                break
    raise RuntimeError(f"no Gemini model answered: {last_err}")


ENGINES: Dict[str, Callable[[Path, argparse.Namespace], str]] = {
    "rapidocr": rapidocr_engine,
    "tesseract": tesseract_engine,
    "production": production_engine,
    "gemini": gemini_engine,
}


# ---------------------------------------------------------------- scoring
@dataclass
class Score:
    doc: str
    engine: str
    tamil_found: int
    tamil_total: int
    latin_found: int
    latin_total: int
    tamil_chars: int
    ec_period: Optional[str]  # "ok", "wrong", "missing" or None when not applicable
    seconds: float
    missed: List[str]

    @property
    def recall(self) -> float:
        total = self.tamil_total + self.latin_total
        return (self.tamil_found + self.latin_found) / total if total else 0.0


def score(doc: str, engine: str, text: str, key: dict, seconds: float) -> Score:
    from app.services.ai_scrutiny_service import find_ec_period
    flat = normalise(text)
    tamil_found = tamil_total = latin_found = latin_total = 0
    missed: List[str] = []
    for term in key["terms"]:
        hit = normalise(term) in flat
        if TAMIL_CHAR.search(term):
            tamil_total += 1
            tamil_found += hit
        else:
            latin_total += 1
            latin_found += hit
        if not hit:
            missed.append(term)
    ec = None
    if key.get("expected_ec_period"):
        found = find_ec_period(text)
        if not found:
            ec = "missing"
        else:
            ec = "ok" if [found[0].isoformat(), found[1].isoformat()] == key["expected_ec_period"] else "wrong"
    return Score(doc, engine, tamil_found, tamil_total, latin_found, latin_total,
                 len(TAMIL_CHAR.findall(text)), ec, round(seconds, 1), missed)


def pct(found: int, total: int) -> str:
    return f"{found}/{total} ({100 * found / total:.0f}%)" if total else "—"


def report(scores: List[Score], engines: List[str]) -> str:
    lines = ["| Document | Engine | Tamil terms | Latin/number terms | All terms | Tamil chars | EC period | Seconds |",
             "|---|---|---|---|---|---|---|---|"]
    for s in scores:
        lines.append(f"| {s.doc} | {s.engine} | {pct(s.tamil_found, s.tamil_total)} | "
                     f"{pct(s.latin_found, s.latin_total)} | {100 * s.recall:.0f}% | {s.tamil_chars} | "
                     f"{s.ec_period or '—'} | {s.seconds} |")
    lines += ["", "| Engine | Tamil terms | Latin/number terms | All terms | EC periods read correctly |",
              "|---|---|---|---|---|"]
    for e in engines:
        es = [s for s in scores if s.engine.split(" (")[0] == e]
        tf, tt = sum(s.tamil_found for s in es), sum(s.tamil_total for s in es)
        lf, lt = sum(s.latin_found for s in es), sum(s.latin_total for s in es)
        ecs = [s.ec_period for s in es if s.ec_period]
        lines.append(f"| {e} | {pct(tf, tt)} | {pct(lf, lt)} | {pct(tf + lf, tt + lt)} | "
                     f"{sum(x == 'ok' for x in ecs)}/{len(ecs)} |")
    return "\n".join(lines)


def unsupported_values_report(texts: Dict[tuple, str]) -> str:
    """
    Invention check (R-39): the values (dates, survey/document/patta numbers, extents) Gemini read that
    Tesseract's reading of the same image does not contain. Each is a candidate invented or misread value.
    Recall rewards reading; this counts what the reader may have made up. Fewer is better.
    """
    from app.services.value_extraction import extract_from_pages
    lines = ["| Document | Gemini values | Not supported by Tesseract | Values |", "|---|---|---|---|"]
    total = unsupported = 0
    for stem in sorted({k[0] for k in texts}):
        gem, tes = texts.get((stem, "gemini")), texts.get((stem, "tesseract"))
        if not gem or tes is None:
            continue
        vals = extract_from_pages([{"page_number": 1, "raw_text": gem, "ocr_engine": "gemini", "crosscheck_text": tes}])
        bad = [v["value"] for v in vals if v["crosscheck"] == "disagrees"]
        total, unsupported = total + len(vals), unsupported + len(bad)
        lines.append(f"| {stem} | {len(vals)} | {len(bad)} | {', '.join(bad[:6])}{' …' if len(bad) > 6 else ''} |")
    lines.append(f"| **All** | {total} | {unsupported} | |")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--samples", type=Path, required=True, help="folder with the sample images (outside the repo)")
    ap.add_argument("--tessdata", type=Path, help="folder with tam.traineddata and eng.traineddata")
    ap.add_argument("--tesseract-lang", default="tam+eng")
    ap.add_argument("--engines", default="rapidocr,tesseract",
                    help="comma-separated; 'gemini' sends the images to Google")
    ap.add_argument("--gemini-model", help="pin one Gemini model (default: GEMINI_MODEL, then the fallbacks)")
    ap.add_argument("--gemini-timeout", type=float, default=90.0, help="seconds per Gemini request")
    ap.add_argument("--only", help="comma-separated sample stems to run (default: all with an answer key)")
    ap.add_argument("--text-out", type=Path, help="write each engine's raw text here (keep it outside the repo)")
    ap.add_argument("--report", type=Path, help="also write the markdown report to this file")
    opts = ap.parse_args(argv)

    engines = [e.strip() for e in opts.engines.split(",") if e.strip()]
    unknown = [e for e in engines if e not in ENGINES]
    if unknown:
        raise SystemExit(f"unknown engine(s): {unknown}; available: {sorted(ENGINES)}")

    scores: List[Score] = []
    texts: Dict[tuple, str] = {}  # (sample stem, engine) -> text, for the unsupported-values check
    only = {s.strip() for s in opts.only.split(",")} if opts.only else None
    for key_file in sorted(GROUND_TRUTH_DIR.glob("*.json")):
        if only and key_file.stem not in only:
            continue
        key = json.loads(key_file.read_text(encoding="utf-8"))
        images = [p for p in opts.samples.glob(f"{key_file.stem}.*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".pdf"}]
        if not images:
            print(f"skip {key_file.stem}: no sample image in {opts.samples}", file=sys.stderr)
            continue
        for engine in engines:
            t0 = time.time()
            try:
                text = ENGINES[engine](images[0], opts)
            except SystemExit:
                raise
            except Exception as err:  # one failing document must not hide the other results
                print(f"{key_file.stem:20s} {engine:10s} ERROR: {err}", file=sys.stderr)
                text = ""
            s = score(key_file.stem, engine, text, key, time.time() - t0)
            texts[(key_file.stem, engine)] = text
            if engine == "gemini" and key_file.stem in GEMINI_USED:
                s.engine = f"gemini ({GEMINI_USED[key_file.stem]})"
            scores.append(s)
            if opts.text_out:
                opts.text_out.mkdir(parents=True, exist_ok=True)
                (opts.text_out / f"{key_file.stem}.{engine}.txt").write_text(text, encoding="utf-8")
            print(f"{key_file.stem:20s} {engine:10s} {100 * s.recall:4.0f}%  missed: {', '.join(s.missed[:6])}"
                  f"{' …' if len(s.missed) > 6 else ''}", file=sys.stderr)

    md = report(scores, engines)
    if "gemini" in engines and "tesseract" in engines:
        md += "\n\n" + unsupported_values_report(texts)
    print(md)
    if opts.report:
        opts.report.write_text(md + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
