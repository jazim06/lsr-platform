# Evaluation

Two evaluations: **OCR** (how well the pipeline reads Tamil Nadu property documents) and **scrutiny** (what each AI engine finds in a case file, [below](#scrutiny-evaluation-p1-22)).

The OCR evaluation measures how well the pipeline reads Tamil Nadu property documents. Used to pick the OCR engine ([phase 1, P1-02/P1-03](../../docs/phases/phase-1-tamil-nadu-real-data.md)) and, later, to check every release.

## Rules

- **Sample files never go in the repo.** Keep them in a folder outside it (we use `lsr/eval-data/`, next to `lsr-platform/`). `fetch_samples.py` refuses to download into the repo.
- The current samples are **public images from third-party websites**: real government formats, with personal details blurred by the publisher. Use them for local testing only. Don't redistribute them, upload them anywhere, or send them to a cloud AI service without agreeing to that first.
- **Real client documents** (Phase 1, P1-10) are anonymised before they reach any developer machine, and never leave the agreed storage.
- Answer keys (`ground_truth/*.json`) contain only printed form labels, place names, dates and officer designations. No personal data.

## What's here

| File | Purpose |
|---|---|
| `samples.tsv` | Manifest: file name, document type, language, whether it has an answer key, public source URL |
| `ground_truth/<file stem>.json` | Answer key: `terms` the OCR must read, plus `expected_ec_period` for ECs |
| `ocr_eval.py` | Runs each OCR engine on each sample with an answer key and prints a markdown report |
| `fetch_samples.py` | Downloads the samples in `samples.tsv` to a folder outside the repo |
| `scrutiny_cases/*.json` | Fictional case files with answer keys for the scrutiny evaluation |
| `scrutiny_eval.py` | Runs each scrutiny engine on the fictional cases and prints a markdown report |

## Run it

From `backend/` with the venv active:

```bash
python -m eval.fetch_samples --to ../../eval-data/public-samples

python -m app.tools.fetch_tessdata       # Tamil + English Tesseract models into backend/tessdata

python -m eval.ocr_eval --samples ../../eval-data/public-samples --text-out ../../eval-data/ocr-output/eval
```

## Scoring

For each document, **term recall** is the share of answer-key terms found in the OCR text. Whitespace is ignored, because OCR spacing varies, and Tamil and Latin/number terms are reported separately. The **EC period** column shows whether the backend's EC parser (`find_ec_period`) reads the expected search period from that engine's text.

Term recall is a floor check, not a full character error rate. It shows whether the words a lawyer looks for come through. Full transcriptions for a character error rate come with the advocate's anonymised cases (P1-10).

## Engines

| Engine | Where it runs | Notes |
|---|---|---|
| `rapidocr` | local | RapidOCR alone, the OCR before P1-04. It has no Tamil model. |
| `production` | local, or cloud if `OCR_CLOUD_ENGINE` is set | The full app pipeline (`pdf_service`): text layer, else the configured OCR engines. |
| `tesseract` | local | The production OCR path (`ocr_service.tesseract_page`, built into PyMuPDF). Models from `TESSDATA_DIR` or `--tessdata`. |
| `gemini` | **Google cloud** | Sends the image to Google. Uses `GEMINI_API_KEY` from `backend/.env`; `--gemini-model` pins a model. Public samples only, until P1-09. |

Term recall rewards an engine for what it reads, not for what it invents. Compare a vision model's numbers against `tesseract`'s and against the image (R-39).

## Add an engine

Write a function `(image_path, opts) -> text` in `ocr_eval.py`, add it to `ENGINES`, and run with `--engines rapidocr,tesseract,<new>`. Cloud engines must read their keys from the environment. They may run on the public samples (approved by the project owner on 2026-11-07). Client documents wait for the data-handling decision (P1-09).

## Add an answer key

Name it after the sample's file stem. List 20–30 terms that appear clearly in the image: form labels first, then place names and dates. Skip anything blurred or personal, and skip ambiguous characters.

## Scrutiny evaluation (P1-22)

Scores what each engine finds in a case file, so the choice of AI provider and prompt is made by numbers (ADR-0005).

**Fictional cases only.** Each file in `scrutiny_cases/` is written in the style of real Tamil Nadu files, including the first real file (P1-18), but every name, number and address is invented. Each file says `"fictional": true`, and the runner refuses any file that doesn't. Never add client documents here.

Each case has:
- `expected`: what a scrutinising advocate would raise.
  - `kind: "code"` items the code checks must find (a test enforces it: `tests/test_phase1_scrutiny_eval.py`).
  - `kind: "judgement"` items only an AI or a person can find.
- `forbidden`: false flags. On every case, the runner also checks that no finding says the title "is clear", "marketable" or "verified", and that no finding uses another state's terms.
- Matching is by regular expressions on a finding's title, description, query and quote (`all`, `any`), optionally limited by `categories` and `severity`.

| Case | What it tests |
|---|---|
| `flat-poa-cash` | Flat (UDS) sold through a power agent for cash; parent deed, GPA, EC and revenue records missing; witness at the agent's address; a page missing |
| `ec-mortgage-patta` | Mortgage in the EC with no release; patta still in the settlor's name; stamp duty 5% instead of 7%; a link deed recited but not furnished |
| `tamil-deed-survey` | Tamil deed and patta: parent deed cited in Tamil, no EC, survey sub-division differs between deed and patta, Tamil "no mortgage" covenant |
| `clean-plot` | Negative control: a complete, consistent file. Nothing critical should be raised |

### Run it

From `backend/` with the venv active:

```bash
python -m eval.scrutiny_eval                                     # rules only (AI off)
python -m eval.scrutiny_eval --engines rules,gemini              # GEMINI_API_KEY in backend/.env
python -m eval.scrutiny_eval --engines gemini --gemini-model gemini-3.5-flash   # one model, no fallback
python -m eval.scrutiny_eval --engines nemotron,nemotron-lightning,gemma-12b    # NVIDIA_API_KEY in backend/.env
python -m eval.scrutiny_eval --engines openai --base-url http://localhost:11434/v1 --model gemma3:12b   # e.g. Ollama
python -m eval.scrutiny_eval --engines rules,gemini --report ../../eval-data/scrutiny-report.md --json-out ../../eval-data/scrutiny.json
```

| Engine | Where it runs |
|---|---|
| `rules` | local: code checks and the rule engine, AI off |
| `gemini`, `vertex` | Google (Gemini API or Vertex AI), from `backend/.env` |
| `nemotron`, `nemotron-think`, `nemotron-lightning`, `gemma-12b` | NVIDIA's API catalog (free trial, **fictional data only**). Get a key at build.nvidia.com and put it in `backend/.env` as `NVIDIA_API_KEY` |
| `openai` | any OpenAI-compatible server (`--base-url`, `--model`, `--api-key-env`) |

`--json-mode json_object` or `none` helps if a server rejects structured output. The report gives, per engine:
- code and judgement items found;
- false flags;
- warnings on the clean file;
- AI flags not in the answer key (read them: some are valid points the key lacks, others are noise);
- how many AI quotes appear word for word in the documents, and how many AI flags the grounding check dropped as invented.
