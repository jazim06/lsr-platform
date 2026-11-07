# Evaluation

Measures how well the pipeline reads Tamil Nadu property documents. Used to pick the OCR engine ([phase 1, P1-02/P1-03](../../docs/phases/phase-1-tamil-nadu-real-data.md)) and, later, to check every release.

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

## Run it

From `backend/` with the venv active:

```bash
python -m eval.fetch_samples --to ../../eval-data/public-samples

# Tamil + English Tesseract models (used by PyMuPDF's built-in Tesseract; no system install needed)
mkdir -p ../../eval-data/tessdata
for l in tam eng; do curl -L -o ../../eval-data/tessdata/$l.traineddata \
  https://github.com/tesseract-ocr/tessdata_best/raw/main/$l.traineddata; done

python -m eval.ocr_eval --samples ../../eval-data/public-samples --tessdata ../../eval-data/tessdata \
  --text-out ../../eval-data/ocr-output/eval
```

## Scoring

For each document, **term recall** is the share of answer-key terms found in the OCR text. Whitespace is ignored, because OCR spacing varies, and Tamil and Latin/number terms are reported separately. The **EC period** column shows whether the backend's EC parser (`find_ec_period`) reads the expected search period from that engine's text.

Term recall is a floor check, not a full character error rate. It shows whether the words a lawyer looks for come through. Full transcriptions for a character error rate come with the advocate's anonymised cases (P1-10).

## Engines

| Engine | Where it runs | Notes |
|---|---|---|
| `rapidocr` | local | The current production path (`pdf_service`). It has no Tamil model. |
| `tesseract` | local | Built into PyMuPDF; needs `--tessdata` with `tam`/`eng` models. |
| `gemini` | **Google cloud** | Sends the image to Google. Uses `GEMINI_API_KEY` from `backend/.env`; `--gemini-model` pins a model. Public samples only, until P1-09. |

Term recall rewards an engine for what it reads, not for what it invents. Compare a vision model's numbers against `tesseract`'s and against the image (R-39).

## Add an engine

Write a function `(image_path, opts) -> text` in `ocr_eval.py`, add it to `ENGINES`, and run with `--engines rapidocr,tesseract,<new>`. Cloud engines must read their keys from the environment. They may run on the public samples (approved by the project owner on 2026-11-07). Client documents wait for the data-handling decision (P1-09).

## Add an answer key

Name it after the sample's file stem. List 20–30 terms that appear clearly in the image: form labels first, then place names and dates. Skip anything blurred or personal, and skip ambiguous characters.
