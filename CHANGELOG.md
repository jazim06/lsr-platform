# Changelog

All notable changes to this project. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Each entry names its task ID.

## [Unreleased] — Phase 1: Tamil Nadu and real data (in progress)

### Added
- **Case Type** at intake (stored as `matter_type`): **Bank / Financial Institution**, **Individual Client** or **Corporate Client**. Client matters need only the client's name, role (purchaser, owner, developer, other) and the property; no bank, branch or loan. They get a Title Verification Report (`TVR/…`), a letter addressed to the client, and pages that say "the client" instead of "the bank". Bank matters, and the AI prompt for them, are unchanged. The client opinion wording needs the advocate's approval before first use. (P1-23)
- The AI provider is a setting: `AI_PROVIDER=gemini` (API key), `vertex` (Gemini on Vertex AI, default region Mumbai), or `openai_compatible` (NVIDIA's API catalog, Ollama, vLLM...), with one retry and fallback policy. Findings from a non-Gemini model are labelled `other_ai`. Production refuses an unknown provider and NVIDIA's free trial endpoint. (P1-21, ADR-0005)
- Scrutiny evaluation: 4 fictional case files with answer keys and `python -m eval.scrutiny_eval`, which scores rules only, Gemini, Vertex AI, Nemotron and other open models on the same cases. (P1-22)
- OCR evaluation harness `backend/eval/` with 15 public TN sample documents (kept outside the repo), 5 answer keys, and a sample downloader. Baseline: RapidOCR reads 0% of Tamil terms; Tesseract `tam+eng` reads 65%. (P1-02)
- `gemini` engine in the OCR evaluation (`--engines gemini`, `--gemini-model`, `--only`). Gemini 3.5 Flash reads 97% of Tamil terms but invents values in blurred fields (R-39). (P1-03)
- Tamil + English OCR (Tesseract, built into PyMuPDF) for scanned pages, and optional Gemini OCR (`OCR_CLOUD_ENGINE=gemini`, off by default) with Tesseract kept as the cross-check. Scans are read in the background (`Extracting Text`); the API reports `readMethod` per document and `ocrEngine` per page. `python -m app.tools.fetch_tessdata` installs the models. (P1-04)
- Title checks on every scrutiny, each with a drafted bank query: cited documents not furnished, sale through a power agent (what to verify), consideration paid in cash, flat (undivided share) documents, revenue records. Accepting a finding creates a Draft query. Scrutiny summary on the scrutiny page. Built from the first real file. (P1-18)
- Values are outlined on scanned pages too, from Tesseract's word positions. (P1-17)
- Check Values: dates, survey / document / patta numbers and extents are read from every page (English and Tamil), cross-checked between OCR engines, and confirmed or corrected by the advocate against the page image; the report page warns while values are unconfirmed. Invention score in the OCR evaluation. (P1-16, ADR-0004)
- Blurred, faint or low-resolution scans are flagged ("Pages N hard to read") and a code check drafts a request for a legible copy. (P1-14)
- Tamil text in the LSR and bank-letter PDFs (Hind Madurai font, HarfBuzz shaping, modern letter forms); a PDF with Tamil is refused rather than printed unshaped. The chamber's place (profile setting) prints under the signature. (P1-08)

### Changed
- Scrutiny uses `gemini-3.5-flash` by default, with `gemini-3.8-flash` as the fallback. `3.8-flash` answered 504/503 on every call on 7 and 29 Nov 2026, and the time it lost could leave the fallback too little budget. A deployment that sets `GEMINI_MODEL=gemini-3.8-flash` must change it. (P1-22)
- Tamil Nadu document types (22, with Tamil names) replace the Karnataka ones throughout: upload menu, checklist, intake ("Patta No.", Tamil Nadu banks), case page, LSR, AI prompt and rule keywords. One list in `backend/app/core/tn_documents.py`, mirrored in `frontend/src/lib/document-types.ts`. (P1-06, R-01)

### Security
- Next.js 16.4.3 → 16.4.6: fixes 7 moderate advisories (cache disclosure and poisoning, SVG bypass in image optimisation, HttpOnly cookie exposure, cross-client response injection). `npm audit` is clean. (P1-19)
- Client data (cases, documents, findings, queries, reports) is no longer stored in the browser; copies left by earlier versions are deleted on load. (P1-15, R-26)

### Fixed
- Tamil deeds: a document cited as "ஆவண எண் 2861/1996" is now checked like an English citation (deed kind and SRO read from the Tamil wording), and the Tamil covenant "எவ்வித அடமானமும் வில்லங்கமும் இல்லாதது" is no longer flagged as a critical charge. (P1-22)
- A deed's "free from all encumbrance … charges" covenant is no longer flagged as a critical charge; a document's own number, date and SRO are no longer taken from cited deeds, and are left empty when unreadable. (P1-18)
- Tesseract fast models: a 24-page scanned deed reads in about 1 minute instead of 7, with the same Tamil accuracy. Run `python -m app.tools.fetch_tessdata` again. (P1-18)
- Valid AI findings about agricultural land on Tamil documents are no longer discarded. (P1-06, R-47)
- The fallback title-flow rule no longer reports "0 years traced" or a "verified" deed when no date was read. (P1-06, R-48)
- The templates page no longer presents an invented bank policy. (P1-06, R-49)
- Blank intake fields stay blank: no invented boundaries ("Road", "Adjacent Property"), branch or loan values, and the LSR prints "Not entered". Cases are created on the server only. Case numbers use the current year. (P1-13, R-45, R-46)
- A `SUPABASE_SERVICE_ROLE_KEY` that is really the anon key, or belongs to another project, is reported at startup, in `/health/details` and in upload errors; production refuses to start. (P1-13, R-44)
- The EC and missing-document code checks now run on every scrutiny, next to the AI's findings, not only when the AI fails. (P1-12, R-42)
- Gemini gets a strict output schema: findings have real titles, and category and severity limited to the allowed values. No invented AI confidence (was 0.95), and AI confidence is no longer displayed. (P1-12, R-43)
- The documents page no longer invents document records (random registration numbers, page counts, "Review Ready") when an upload fails; it shows each document's real reading status. (P1-04, R-40)
- Garbled Tamil text layers are OCR'd instead of kept; good Tamil text layers are no longer destroyed by OCR. (P1-04, R-02)
- AI scrutiny never ran: the Gemini timeout was 15 ms (google-genai uses milliseconds). It now uses a real timeout, retries on 503/429, falls back to `GEMINI_FALLBACK_MODELS`, and keeps a total time budget. Findings record the model used. (P1-11, R-38)
- Landing page and case overview no longer claim verified citations, certified reports or digital sign-off; an empty Khata number no longer shows "Registered". (P1-01, R-35)
- The EC rule reads Tamil search periods ("<date> (முதல்) <date> வரை"), including OCR-garbled ones. (P1-05, R-37)

### Developer setup
- **Before deploying P1-23:** apply `supabase/migrations/20261226_phase1_matter_type.sql`. Local SQLite: `ALTER TABLE cases ADD COLUMN matter_type VARCHAR(20) NOT NULL DEFAULT 'bank'; ALTER TABLE cases ADD COLUMN client_role VARCHAR(50);` or delete `backend/lsr_local.db`.
- **Before deploying:** apply `supabase/migrations/20261107_phase1_ocr_provenance.sql`, `20261107_phase1_profile_place.sql`, `20261113_phase1_scan_quality.sql`, `20261113_phase1_extracted_values.sql`, `20261113_phase1_ocr_words.sql` and `20261129_phase1_ai_provider.sql`; `pip install -r requirements.txt` adds `uharfbuzz`. Local SQLite: add the two `document_pages` columns or delete `backend/lsr_local.db`.
- Run `python -m app.tools.fetch_tessdata` once (the Docker image does it at build). New settings: `TESSDATA_DIR`, `OCR_TESSERACT_LANGS`, `OCR_CLOUD_ENGINE`, `OCR_CLOUD_TIMEOUT_SECONDS`.
- `.dockerignore` files keep secrets, local data and `node_modules` out of images. (R-41)
- New AI provider settings (P1-21): `AI_PROVIDER`, `VERTEX_PROJECT`, `VERTEX_LOCATION`, `OPENAI_COMPAT_BASE_URL`, `OPENAI_COMPAT_API_KEY`, `OPENAI_COMPAT_MODEL`, `OPENAI_COMPAT_FALLBACK_MODELS`, `OPENAI_COMPAT_JSON_MODE`, `OPENAI_COMPAT_EXTRA_BODY`. The `GEMINI_TIMEOUT_SECONDS`, `GEMINI_TOTAL_BUDGET_SECONDS` and `GEMINI_RETRIES` policy applies to every provider. `NVIDIA_API_KEY` in `backend/.env` is read only by the scrutiny evaluation.
- New backend settings: `GEMINI_FALLBACK_MODELS` (default `gemini-3.8-flash` since P1-22; was `gemini-3.5-flash`), `GEMINI_TIMEOUT_SECONDS` (45), `GEMINI_TOTAL_BUDGET_SECONDS` (100), `GEMINI_RETRIES` (2).
- `pip install --prefer-binary` (Intel Macs otherwise compile PyMuPDF from source); `backend/.env.example` has safe local defaults.

## [Unreleased] — Phase 0: stop the bleeding (merged to `main` 2026-11-07, not yet deployed)

Operators: read **Upgrade notes** at the bottom before deploying.

### Added
- Development workflow and documentation: `CLAUDE.md`, `AGENTS.md`, `docs/` (product, roadmap, workflow, codebase review, ADRs 0001–0003, Phase 0 plan). (P0-00)
- Report outcome **Opinion Pending**, the default for new cases. The API returns `opinionConclusion`, the fixed wording for the chosen outcome. (P0-01, P0-02)
- Bank letter PDF with approved queries only: `GET /api/v1/cases/{id}/queries/letter.pdf`, plus a "Bank Letter (PDF)" button. (P0-05)
- `detectionSource` on every finding (`gemini`, `rule_engine`, `advocate`, `legacy`), with labels in the UI and a "rule checks only" banner. (P0-04)
- Finding category **Other Observation**. (P0-04)
- EC rule that reads the EC period, joins consecutive ECs, reports gaps, and drafts a query for the missing period. (P0-03)
- Real forgot/reset password through Supabase. (P0-11)
- Phase 0 test suite: 54 new tests in `backend/tests/test_phase0_*.py`. (P0-01 – P0-12)

### Changed
- The LSR conclusion follows the chosen opinion. Empty sections print `[Not yet written by the advocate]`. The PDF includes every section the advocate edits. The letterhead comes from the chamber profile. The page size is A4. (P0-01)
- Signing (now "Approve for Issue") requires an opinion and a flow-of-title narrative. Approval wording no longer claims a digital signature. (P0-01, P0-02)
- Bank queries start as drafts with no approved text. Approving snapshots the wording. Editing an approved query returns it to Draft. "Sent to Bank" requires approval. (P0-05)
- Document confidence is measured: text layer = 1.0, OCR = engine score, unreadable = 0. Undetected dates show "Not detected". Failed extraction shows `Failed`. (P0-10)
- The frontend shows only what the server confirmed for reports, queries and findings, and shows the server's reason when it refuses. (P0-01, P0-02, P0-05)
- Activity page renamed "Recent Activity", with no audit-log claim. Team page shows only the signed-in advocate. Templates page marked preview-only. (P0-11)

### Fixed
- The PDF called a "Defective" title "valid, marketable". (P0-01, R-07)
- The rule engine called a 5-year EC "30-year verified". (P0-03, R-06)
- "Patta / Chitta not furnished" findings were discarded as hallucinations. (P0-12, R-03)
- Unknown AI categories became "Chain of Title Break"; unmatched findings were pinned to the first document. (P0-04, R-05)
- PDF generation crashed on `&` or `<` in advocate text. (P0-01, R-31)
- Manual findings sent a made-up document id; links to documents of other cases are now rejected. (P0-04, R-28)
- Order-dependent backend tests. (R-29)

### Security
- Production really runs as production: `ENVIRONMENT` is accepted as an alias of `APP_ENV`, and `DEBUG` defaults to off and is forced off in production. The registration confirmation link is returned only in development and is never logged. (P0-06, R-15)
- Tokens are accepted only in the `Authorization` header (`?token=` removed). Documents and PDFs load as `blob:` URLs. (P0-07, R-16)
- Fail closed: a storage failure returns 503 with nothing saved; no silent local-disk or SQLite fallback in production; a missing file returns 404, not a blank PDF. (P0-08, R-19)
- No hardcoded Supabase project URL in the backend or the frontend. (P0-06, R-17, R-33)
- Confidential architecture PDFs moved out of `frontend/public/`. `backend/storage/` is git-ignored. (P0-09, R-18)

### Removed
- Invented report narratives and conditions (server and browser), preset opinion, fake team members, the artificial 1.2 s delay, the mock password-reset link, the "Clean Title Verified" and "Identity Verified" labels. (P0-01, P0-02, P0-11)

### Upgrade notes
1. Apply `supabase/migrations/20261106_phase0_safety.sql` before deploying the backend. Then run its follow-up queries.
2. The backend needs `APP_ENV=production`, a PostgreSQL `DATABASE_URL`, `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`. It refuses to start in production on SQLite.
3. The frontend build needs `NEXT_PUBLIC_SUPABASE_URL`.
4. Add `https://<frontend-domain>/reset-password` to the Supabase Auth redirect URLs.
5. Delete any local `backend/lsr_local.db`.
