# Phase 1 — Tamil Nadu and real data

- **Started:** 2026-11-07 · **Branch:** `phase-1/tamil-nadu-real-data` · **Status:** in progress
- **Goal:** the platform reads real Tamil Nadu documents (Tamil and English, typed and scanned) and checks them against what the advocate's banks actually require.
- **Exit criteria:** see [ROADMAP.md](../ROADMAP.md#phase-1--tamil-nadu-and-real-data-12-weeks).

## Measured baseline (2026-11-07)

Public Tamil Nadu sample documents: patta/chitta, A-register, EC (bilingual and Tamil-only), patta transfer order. Scored with [`backend/eval/ocr_eval.py`](../../backend/eval/README.md) against answer keys of printed labels and place names (130 terms).

| Engine | Tamil terms read | Latin/number terms read | EC periods read correctly |
|---|---|---|---|
| RapidOCR (current production path) | **0 / 102 (0%)** | 24 / 28 (86%) | 1 / 2 |
| Tesseract `tam+eng` (built into PyMuPDF), before P1-05 | 66 / 102 (65%) | 21 / 28 (75%) | 1 / 2 |
| Tesseract `tam+eng`, after P1-05 | 66 / 102 (65%) | 21 / 28 (75%) | **2 / 2** |
| Gemini `gemini-3.5-flash` vision (2026-11-07, P1-03) | **99 / 102 (97%)** | 28 / 28 (100%) | 2 / 2 |

Findings:
- RapidOCR's model has no Tamil. It turns Tamil into Latin and Chinese junk ("ficmiounajacauug", "山") **and reports 0.66–0.98 confidence** on that junk (R-36).
- Tesseract reads most labels and place names (மாவட்டம் : சென்னை, வட்டம் : மதுரவாயல்). It confuses similar letters (த→க, கி→ங) and drops spaces. It is weaker on dense EC tables. 65% is not good enough to rely on.
- Gemini reads clear Tamil and English almost perfectly and marks most blurred text `[unclear]`. But on blurred or half-visible fields it sometimes **writes a value that is not there**. On the 5 samples it invented an extent ("180 சென்ட்", where the image is blurred), guessed half-visible values (subdivision "2/8" vs "2/3"; year "2020" vs "2021"), and changed a visible village name (காக்காபள்ளம் → காக்காள்பள்ளம்). Term recall does not catch this. See R-39 and [ADR-0004](../decisions/0004-machine-read-values-are-unconfirmed.md).
- Gemini took 17–44 s per page (Google reported high demand that day). A 40-page file needs background jobs (Phase 2, R-21).
- The Tamil EC states its period as "01-Jan-2015 (முதல்) 22-Jan-2025 வரை". The Phase 0 parser only knew "to/till/-" and missed it even when OCR was correct (fixed: P1-05).

## Tasks

### [x] P1-02 OCR evaluation harness and public sample set v0

- **Problem:** R-24. Engine choices were being made without measurement, on English fixtures only.
- **Change:**
  - `backend/eval/`: `ocr_eval.py` (pluggable engines; term recall split by script; EC-period check), `fetch_samples.py`, `samples.tsv` (15 public TN samples with source URLs), and 5 answer keys in `ground_truth/`.
  - Sample images are kept outside the repo.
- **Evidence:** the baseline table above. `fetch_samples` re-downloads all 15 files byte-identical, and refuses to write inside the repo.

### [x] P1-05 Tamil EC search period

- **Problem:** Tamil ECs write "<date> (முதல்) <date> வரை". The EC rule reported "could not be read" on a perfectly read Tamil EC.
- **Change:** `find_ec_period` also matches "<date> … <date> வரை" (up to 20 characters between the dates, so a garbled "(முதல்)" is tolerated) and "<date> முதல் <date>". The second date may not be cut short.
- **Evidence:** `tests/test_phase1_ec_period.py` (7 tests), including the exact garbled Tesseract line from the public sample. EC periods on the samples: 1/2 → 2/2. Full suite: 120 passed, 2 skipped.

### [x] P1-01 Remove unverified claims from the landing page (R-35)

- **Change:**
  - Landing page: "verified page citations", "Certified LSR Generation", "digital advocate sign-off", "Bank-Standard 30-Year Chain Scrutiny" and "Statutory Advocate Opinion Standards" are replaced with what the product does today. It now says "The system drafts. The advocate decides.", says that Tamil scans are not read yet, and says DSC is not supported.
  - Case overview: "Certified LSR / Signed & Certified" becomes "Legal Scrutiny Report / Approved for issue". An empty Khata number shows "Not provided" instead of the invented "Registered".
- **Evidence:** `tsc` clean; ESLint unchanged at the 6/1 baseline (none in the changed files); `next build` OK. A grep for the removed phrases in `frontend/src` finds none. The Khata/BBMP fields remain and are replaced in P1-06.

### [~] P1-03 OCR engine decision

- **Measured so far** (5 public samples, 130 answer-key terms): RapidOCR 18%, Tesseract `tam+eng` 67%, Gemini 3.5 Flash 98%. Gemini also invents values in blurred regions (see findings above).
- **Provisional direction**, not decided until P1-09 and the advocate's real cases (P1-10):
  - Gemini, or another vision model, transcribes.
  - A second engine (Tesseract) cross-checks every number, date and survey number. Disagreements are flagged.
  - Every machine-read value stays "unconfirmed" until the advocate confirms it against the page image ([ADR-0004](../decisions/0004-machine-read-values-are-unconfirmed.md), proposed).
- Still to do: Google Document AI, and Tesseract with preprocessing; a hallucination metric, i.e. values written where the answer key marks the text as blurred; cost per case; the decision ADR.
- Candidates:
  - **Tesseract** (local, free, 65% today). Try preprocessing (binarise, deskew, upscale), `tam` alone, and page-segmentation modes.
  - **Gemini** vision on page images. Already in the stack; needs `GEMINI_API_KEY`.
  - **Google Document AI** OCR.
  - **Claude** vision.
- Cloud engines run only after P1-09 allows sending these samples.
- Decide on: Tamil term recall on the eval set (target ≥ 90% of answer-key terms), EC-period accuracy, seconds per page, cost per case, and data handling.
- Record the decision and numbers in ADR-0004.

### [x] P1-04 Fix the extraction path (R-02, R-36, R-40)

- **Change, backend:**
  - **Text-layer check** counts all letters, Tamil included, so a good text layer is never replaced by OCR. A *garbled* layer (a PDF that shows Tamil but extracts "தȟǛநாȅ", i.e. Latin-Extended or private-use characters, or words mixing Tamil and Latin) is OCR'd instead of kept.
  - **OCR engines** (`app/services/ocr_service.py`):
    - **Tesseract `tam+eng`** (built into PyMuPDF) is the default. It renders A4 scans at about 300 DPI and screenshots at 150 DPI or more, which measured best: 72% of Tamil terms against 65%.
    - **Gemini** reads scans only when `OCR_CLOUD_ENGINE=gemini` (off by default, P1-09). Tesseract's text is then kept in `crosscheck_text`.
    - **RapidOCR** is only a last resort when the Tamil models are missing, and is labelled "English only".
  - **Provenance:** every page stores `ocr_engine`; the API returns `readMethod` per document and `ocrEngine`/`crosscheckText` per page. OCR pages carry no confidence (R-36). Document `confidenceScore` is now the share of pages read from the text layer.
  - **Background reading:** digital PDFs are read during the upload. Scans return at once with status `Extracting Text` and are read after the response. Scrutiny returns 409 while any document is still being read. At startup, documents left half-read by a restart for more than 10 minutes are marked `Failed`.
  - **Setup:** `python -m app.tools.fetch_tessdata` downloads the checksum-pinned models (tessdata_best 4.1.0); the Dockerfile runs it.
  - Migration `20261107_phase1_ocr_provenance.sql`. `/health/details` reports the OCR engines.
- **Change, frontend (R-40):**
  - The documents page no longer invents document records. On a failed upload it used to add a local document with a random registration number, a random page count, "Review Ready" at 95%, and a success toast. Uploads now go to the server only, and failures show the server's reason.
  - Removed the registration number, SRO and date fields, which were never saved.
  - Real status per document (READING… / READ + how it was read / NOT READABLE) replaces the hardcoded "EXTRACTED · Ready". The page refreshes while documents are being read.
  - "Doc No. not detected" replaces "Unregistered / Draft". The scrutiny viewer names the engine that read each page.
- **Evidence:**
  - `tests/test_phase1_ocr_pipeline.py`: 18 tests, two with real Tesseract on shaped Tamil, which skip without the models.
  - Backend: 152 passed / 2 skipped with the models, 150 passed / 4 skipped without.
  - Eval, production Tesseract path: 72% of Tamil terms, 82% of Latin, 2/2 EC periods.
  - End to end (temporary DB): the Tamil EC scan upload returned `Extracting Text`, was read by Tesseract in the background in 21 s, then scrutiny returned 2 Gemini findings.
  - Frontend: `tsc` clean, ESLint at baseline, `next build` OK.
- **Not done here:**
  - Text layers in legacy ASCII Tamil fonts (e.g. Bamini) extract as plausible-looking ASCII and are not detected yet. This needs real samples (P1-10).
  - There is no "re-read" button for documents read before P1-04.

### [x] P1-12 Code checks run alongside the AI (R-42), structured AI output (R-43)

- **Problem:**
  - R-42: the deterministic checks ran only when Gemini failed, so when the AI answered, a short EC was flagged only if the model noticed it.
  - R-43, found in the live check: Gemini chose its own field names ("issue" instead of "title"), so findings arrived as "Discrepancy #1". With no confidence in the reply, the app **invented 0.95**, and the UI showed it as "AI confidence: 95%".
- **Change:**
  - **Code checks always run**, listed after the AI's findings and labelled `rule_engine`: no documents, no EC furnished, and the EC search period (read, short, gaps, unreadable). They come from `_code_checks`, shared with the rule-engine fallback.
  - The weak heuristics stay fallback-only: year-from-filename chain estimate, English boundary regex, mortgage keyword.
  - Overlapping AI findings are **not** removed automatically, because an AI finding may raise a different issue. Both are shown, and the advocate decides.
  - "No EC furnished" is no longer pinned to the first document (R-05).
  - **Gemini structured output:** `response_schema` fixes the field names and limits category and severity to the allowed values. There is no confidence field.
  - Parser: `title`, else `issue`, else the start of the description.
  - **Confidence:** a missing confidence is stored as 0.0, not 0.95. The UI no longer shows AI confidence; it shows "Draft · check against the page" (ADR-0004). The completion toast counts AI flags and rule checks.
- **Evidence:**
  - `tests/test_phase1_code_checks.py`: 8 tests. Three older tests now count only AI findings. Full suite: 160 passed, 2 skipped.
  - Live run on the fictional sample files with `gemini-3.5-flash` (`3.8-flash` hit 504):
    - "Missing Prior Link Deed (Settlement Deed)", quoting the deed;
    - "Missing Revenue Records (Patta / Chitta / Adangal / FMB)";
    - "Incomplete Encumbrance Certificate Search Period";
    - plus the code check "EC Covers Only 6 Years — 30 Required".
  - Frontend: `tsc` clean, ESLint at baseline, build OK.

### [x] P1-06 Tamil Nadu document types and vocabulary (R-01, R-47, R-48, R-49)

- **Change:**
  - **Document types:** one list of 22 Tamil Nadu document types with Tamil names and groups (title, succession, encumbrance, revenue, approvals, identity) in `backend/app/core/tn_documents.py`. The frontend copy is `frontend/src/lib/document-types.ts`, and a test keeps the two identical.
  - Values that were not Karnataka-specific keep their spelling, so existing documents and the EC / prior-deed rules still work. Khata and RTC are gone.
  - **UI:**
    - The type menu is grouped and bilingual, and documents show "Patta / Chitta · பட்டா / சிட்டா".
    - The upload checklist names TNREGINET, patta/chitta, A-register, adangal, FMB, TSLR and DTCP/CMDA, and says each bank's list may differ.
    - Intake asks for a "Patta No." and lists Tamil Nadu banks (Indian Bank, IOB, TMB, KVB, City Union Bank). The Bangalore example address is replaced by a Chennai one.
    - The case page and the LSR say "Patta No.". The field keeps the name `khata_number` to avoid a schema change.
  - **Templates (R-49):** the preview templates presented an invented "State Bank of India" policy with Karnataka documents. They are replaced with two labelled Tamil Nadu *examples* that name no bank.
  - **AI prompt:**
    - Tamil Nadu context: TNREGINET, Form 15/16, Revenue Department records, DTCP/CMDA, and the bilingual document list.
    - Evidence is quoted verbatim, Tamil stays Tamil, no translation.
    - No other states' terms.
  - **Keyword lists:**
    - Long-document page selection and the fallback mortgage rule (அடமான, ஜப்தி) now include Tamil words.
    - EC detection also matches வில்லங்க.
  - **R-47:** the agricultural-claim filter knew only English (plus Karnataka terms), so it discarded valid findings on Tamil documents that say நன்செய் / புன்செய். It now includes Tamil terms.
  - **R-48:** with no readable deed date, the fallback rule reported "30-Year Chain Continuity Deficit (0 Years Traced)" and "Earliest verified deed". It now says "Title Flow Period Not Detected — Check Prior Link Deeds". The title is now "Prior Link Deeds Needed — Earliest Dated Document <year> (<n> Years)", with no "verified". Years in file names such as `Sale_Deed_2016.pdf` are now found.
- **Evidence:**
  - `tests/test_phase1_tn_vocabulary.py` (9 tests): the lists match; no Karnataka terms in runtime code; Tamil Nadu prompt; Tamil agricultural finding kept; Tamil mortgage recital flagged; Tamil EC file name; "Patta No." in the LSR.
  - Plus 1 test for the unknown-period case. Full suite: 176 passed, 2 skipped.
  - Frontend: `tsc` clean, ESLint at baseline, build OK.
  - Live run on the public Tamil patta and EC: both Gemini models answered 504 under load, and the labelled rule checks ran. A direct call with the same 2,046-token request took 30 s. So the 45 s per-attempt limit is tight on busy days (see `GEMINI_TIMEOUT_SECONDS`).
- **To confirm with the advocate:** the Tamil names, and which types his banks use.

### [ ] P1-07 Bank × property-type checklists (needs the advocate)

Store each bank's required-document list per property type (e.g. house site, flat, agricultural land, inherited property) in the database. The missing-document rule uses it instead of the hardcoded list.

### [x] P1-08 Tamil text in generated PDFs; chamber place

- **Problem:** the LSR and bank-letter PDFs used Helvetica, which has no Tamil glyphs, so Tamil names, addresses and advocate text printed as empty boxes. The signature block had a blank "Place: ____".
- **Change:**
  - **Font:** Hind Madurai (OFL, Indian Type Foundry) covers Tamil and Latin, plus ₹ and quotes, in one font, bundled in `backend/app/assets/fonts/` with its licence and checksums.
    - **Shaping:** Tamil is shaped with HarfBuzz (`uharfbuzz`, now in requirements.txt). Every paragraph style sets `shaping=1`, because ReportLab shapes only when the style asks for it.
    - **Why one font:** Noto Sans + Noto Sans Tamil was tried first. ReportLab shapes a whole word with the font of its first fragment, so mixed words broke: "தெரு," lost its comma and "பட்டா.pdf" lost ".pdf".
    - **Modern letters:** ReportLab enables `dlig` by default, and in Hind Madurai that selects the pre-1978 letter forms for ணை / லை / ளை / னை. It is switched off.
    - **Fail closed:** if shaping is unavailable, a PDF containing Tamil is refused (`TamilPrintingUnavailable`) rather than printed with vowel signs in the wrong order.
  - **Documents examined:** the LSR table shows document types with their Tamil names.
  - **Place:** `profiles.place` (migration `20261107_phase1_profile_place.sql`) is set on the profile page. It prints under the signature on the LSR and above the date on the bank letter; blank stays "____".
- **Evidence:**
  - `tests/test_phase1_pdf_tamil.py`, 7 tests:
    - fonts used;
    - shaping on;
    - modern letter forms (னை = 2 glyphs);
    - refusal without shaping;
    - Tamil bank letter;
    - **OCR round trip:** Tesseract reads சென்னை, வேளச்சேரி, முருகன் and செட்டில்மெண்ட் back from the printed LSR;
    - place printed.
  - Full suite: 183 passed / 2 skipped with the OCR models, 180 / 5 without. Frontend `tsc` clean, ESLint at baseline, build OK.
  - Visual check of a Tamil LSR page.
- **Known limitation:** copying Tamil text *out of* the generated PDF yields garbled characters, because ReportLab stores shaped glyphs without the original text. Printing and on-screen reading are correct; search and copy-paste of Tamil in the PDF are not.

### [ ] P1-09 Data-handling decision for documents and AI (R-20, needs the advocate)

Before any client document or sample goes to a cloud OCR/AI service, settle what the advocate's bank empanelment terms allow:
- India-region processing
- retention and training opt-out
- whether sending documents to a third party needs consent

Record the answer in an ADR.

### [ ] P1-10 Real anonymised cases → evaluation set v1 (needs the advocate)

5 cases first, then 20–30. For each case collect the documents received, the advocate's queries to the bank, and the final LSR. Anonymise before they reach any developer machine. Add full transcriptions for a character error rate, and check the missing-document checklist against his real queries.

### [x] P1-11 Gemini retry, model fallback and a real timeout (R-38)

- **Problem:**
  - R-38: the Gemini client was created with `HttpOptions(timeout=15.0)`, which google-genai reads as **15 milliseconds**. Every real AI call timed out in under 0.1 s, so the AI path never ran in any environment. Before Phase 0, the rule-engine results were shown as AI output.
  - On 2026-11-07, `gemini-3.8-flash` also answered 503 (overloaded) and 504 (deadline exceeded).
- **Change:**
  - Timeouts are in milliseconds.
  - The primary model (`GEMINI_MODEL`) is retried on 503/429/500 with a 1 s, then 3 s backoff. Then each model in `GEMINI_FALLBACK_MODELS` (default `gemini-3.5-flash`) is tried.
  - A 404 (retired model), a 504, a timeout or bad JSON moves to the next model at once. A 401/403 (bad key) stops.
  - A total time budget (`GEMINI_TOTAL_BUDGET_SECONDS`, default 100) bounds the request, and each attempt is limited to `GEMINI_TIMEOUT_SECONDS` (45).
  - Findings record the model that produced them (`ai_model`).
  - A bare JSON list from the model no longer crashes the parser.
  - When every model fails, the rule engine runs and is labelled as such (P0-04).
- **Evidence:**
  - `tests/test_phase1_gemini_fallback.py`: 14 tests (retry, fallback, 404, 504, timeout, bad key, bad JSON, budget, milliseconds).
  - Full suite: 134 passed, 2 skipped.
  - Live run on the fictional sample files: `3.8-flash` 504 → `3.5-flash` answered, 3 grounded findings. That took 192 s before the 504 and budget rules, 49 s after.

### [x] P1-13 No invented case data; wrong storage key reported (R-44, R-45, R-46)

- **Problem:**
  - R-44: the anon key was pasted as `SUPABASE_SERVICE_ROLE_KEY`. Uploads would fail with only "HTTP 4xx".
  - R-45: when the server could not create a case, the browser created one locally with a made-up number and said "Case Created"; every upload to it would then fail.
  - R-46: blank intake fields were filled with invented values: boundaries "As per deed / Road / Adjacent Property", "Main Branch", "To be sanctioned". These went into the AI prompt, the boundary check and the **printed LSR** ("South: Road").
  - The backend also numbered cases `LSR-2026-…` whatever the year.
- **Change:**
  - `storage_service.supabase_key_problem()` decodes the key's role and project, and the result is reported at startup (production refuses to start), in `/health/details` and in the upload error.
  - Cases are created on the server only; failures show the server's reason.
  - Blank fields stay blank, and the report prints "Not entered".
  - Case numbers are `LSR-<current year>-XXXXXX`, generated by the server.
- **Evidence:**
  - `tests/test_phase1_storage_key.py` (3) and `tests/test_phase1_case_intake.py` (3). Full suite: 166 passed, 2 skipped.
  - The running dev backend reports the anon-key problem.
  - Frontend: `tsc` clean, ESLint at baseline, build OK.

### [x] P1-14 Flag blurred or faint scans; draft a request for a legible copy

- **Problem:** a blurred, faint or low-resolution scan was read anyway, and OCR or the AI then guessed (R-39). The advocate's usual response, asking the bank for a legible copy, was not offered.
- **Change:**
  - `ocr_service.scan_quality()` rates each scanned page good / poor / blank, using the variance of the Laplacian around the visible marks at 1600 px. It takes about 0.13 s per page.
  - The result is stored in `document_pages.scan_quality` (migration `20261113_phase1_scan_quality.sql`). The API returns `hardToReadPages` per document, and the documents page shows an amber "Pages N hard to read" badge.
  - A code check (alongside the AI) reports "Not Clearly Legible: <file> (pages N)" with a draft request for a legible copy. Pages that show marks but yielded no text count; blank pages do not.
- **Calibration** (public samples plus blurred copies):
  - All 15 original scans rate good (lowest score 541).
  - Heavy blur: 15 of 15 poor.
  - Light blur: 10 of 15 poor.
  - Low resolution: 6 of 15 poor.
  - The threshold is conservative so normal scans are not flagged; re-tune it on the advocate's real scans (P1-10).
- **Evidence:** `tests/test_phase1_scan_quality.py`, 7 tests. Full suite: 192 passed, 2 skipped.

### [x] P1-15 No client data in browser storage (R-26)

- **Problem:** cases, documents (with extracted text snippets), findings, queries and reports were written to `localStorage`. They stayed on the computer after logout and could be read by the next user of a shared office machine.
- **Change:**
  - Client data is held in memory only and loaded from the server at login and on each case page.
  - On load, copies stored by earlier versions are deleted.
  - Only UI preferences and the sidebar state remain in browser storage.
  - Supabase's own login session (supabase-js) is still kept in the browser; signing out removes it.
- **Evidence:** `tests/test_phase1_browser_storage.py` fails if any frontend code (other than those two files) writes to localStorage, sessionStorage or IndexedDB, and checks the purge list. Frontend `tsc` clean, ESLint at baseline, build OK.

### [x] P1-16 Machine-read values confirmed against the page (ADR-0004); invention score

- **Change:**
  - `app/services/value_extraction.py` reads dates, survey numbers, document numbers, patta numbers and extents (English and Tamil, e.g. புல எண், பட்டா எண், ஏக்கர், சென்ட்) from every page at upload. Each value is stored in `extracted_values` (migration `20261113_phase1_extracted_values.sql`) with its page, context, engine and a cross-check:
    - `exact`: from the PDF's text layer;
    - `agrees` / `disagrees`: a Gemini reading compared with Tesseract's reading of the same page;
    - `single_engine`: only one engine read it.
  - API:
    - `GET /cases/{id}/values`;
    - `POST /cases/{id}/values/refresh`, which re-reads stored pages and keeps values already reviewed;
    - `PATCH /values/{id}` (confirm / correct / reset);
    - `GET /documents/{id}/pages/{n}/image?highlight=…`, a page image with the value outlined when the page has a text layer.
  - New **Check Values** page per case:
    - filters: to review, engines disagree, all;
    - per value: View page, Confirm, Correct, Undo;
    - a warning that machine-read values can be wrong.
  - The documents page links to it. The report page warns while values are unconfirmed.
  - **Invention score** in `backend/eval/ocr_eval.py`: when Gemini and Tesseract both run, it counts the values Gemini read that Tesseract does not support. On the saved public-sample run: 2 of 10, including the invented "180 சென்ட்".
- **Not yet (ADR-0004 is still proposed):**
  - Report approval is warned, not blocked, while values are unconfirmed.
  - Values are not yet linked to specific report sections.
  - Names are not extracted.
- **Evidence:** `tests/test_phase1_values.py`, 10 tests:
  - English and Tamil extraction;
  - the R-39 values marked `disagrees`;
  - confirm / correct / reset;
  - refresh keeps reviewed values;
  - page image highlighting;
  - delete cascade;
  - another advocate gets 404.

  Full suite: 202 passed, 2 skipped. Frontend `tsc` clean, ESLint at baseline, build OK.

### [x] P1-17 Outline values on scanned pages

- **Problem:** most bank documents are scans, and on scans "View page" showed the whole page with no outline, so the advocate had to search for the value by eye.
- **Change:**
  - When Tesseract reads a page (as the main reading or the cross-check), its word positions are saved in `document_pages.ocr_words` (migration `20261113_phase1_ocr_words.sql`).
  - The page image outlines the shortest run of words that contains the value.
  - If a value cannot be located, that is shown too: it usually means the engine that keeps word positions did not read it.
  - Fixed: the page image crashed ("is no PDF") for JPEG/PNG uploads. They are now converted to a one-page PDF before drawing.
- **Evidence:**
  - On the public Tamil EC scan, all 3 dates are located, and the outline sits exactly on "22-Jan-2014" (visual check).
  - 2 new tests: word-run search, and a PNG upload outlined from OCR word positions.
  - Full suite: 204 passed, 2 skipped.

### [x] P1-18 First real file: title checks, honest document details, fast OCR

The advocate shared one real client file: a Chennai sale deed of an undivided share of land (a flat), 24 scanned pages on stamp paper, executed through a power agent. It was processed **locally only**: Tesseract, AI off, nothing in the repo. The file and its OCR text stay off GitHub and out of the cloud. A manual scrutiny of the copy was compared with what the system produced.

| Point from the manual scrutiny | Before (system as built) | After P1-18 |
|---|---|---|
| Parent sale deed cited but not furnished | — (only a generic "prior link deeds" estimate, with a nonsense period) | ✅ "Cited Sale Deed Not Furnished", with a draft query naming the document number and SRO |
| Sale through a power agent (registered GPA, 2 weeks before the sale) | — | ✅ What to verify: registered, authorises sale and receipt of consideration, in force, principal alive; draft query |
| Earlier transfer (the parent sale) also through a power agent | — | ✅ Covered by the same finding (pages listed, "including earlier transfers recited") |
| Consideration paid in cash to the agent | — | ✅ Warning, with the power-of-attorney point |
| Undivided-share (flat) sale: construction agreement, plan approval, completion certificate, UDS statement | — | ✅ Draft query, with the survey number |
| No EC | ✅ | ✅ The query now names the survey number and asks for every transaction |
| No patta / chitta, A-register, FMB, tax receipt | — | ✅ Draft query, with the survey number |
| Survey number, extents, dates, document numbers | Partly (missed "23rd Day of October 2013") | ✅ Deed-style dates read. An OCR misread of one digit in a parent deed's date on one page shows up as two different dates in Check Values. |
| **False "critical" charge** from the covenant "free from all encumbrance … charges of any kind" | ❌ flagged | ✅ Negated statements skipped; a real mortgage recital is still flagged |
| Document number / date / SRO of the deed | ❌ Wrong: a cited GPA's number, a parent deed's date, garbage office | ✅ Number and date left empty (handwritten seal, OCR-garbled date); SRO read correctly |
| Reading time (24 scanned pages) | ~7 min idle (42 min with other jobs running) | **61 s** (Tesseract fast models: same Tamil accuracy on the eval set, 72% of Tamil terms; Latin 22/28 vs 23/28) |
| Registration endorsement roles that appear swapped (photos and thumb impressions) | — | — needs a person, or a vision model (P1-09) |
| Handwritten corrections in the deed text | — | — same |
| Copy has 24 of 26 pages (seal says 26) | — | — handwritten page numbers are not read by OCR |
| Stamp duty = 7% of consideration (stamp paper values) | — | — OCR reads the stamp value on 2 of 20 papers only |
| "Survey No. … ad" wording, witness address same as the agent's | — | — judgement; the AI or the advocate |

**Also changed:**
- Accepting a finding now creates a **Draft bank query** from its drafted text, linked to the finding. It still needs the advocate's approval (ADR-0002).
- The scrutiny page shows a summary: "To request from the bank" and "To check yourself".
- Query codes use the current year and are never reused after a delete.
- "Construction Agreement" is a new document type.

**Evidence:**
- `tests/test_phase1_title_checks.py`, 14 tests on fictional text in the same style as the real deed, including regressions for the false charge and the wrong document number.
- Full suite: 218 passed, 2 skipped. Frontend `tsc` clean, ESLint at baseline, build OK.

**Remaining gaps from this file:**
- Endorsement-role check, handwritten corrections, page-count check and stamp-duty check need image-level reading (a vision model, once P1-09 allows it) or a person.
- Value conflicts (the same parent deed with two different dates) are visible in Check Values but not flagged.

### [x] P1-19 Next.js security update

`next build` warned that Next.js 16.4.3 has known vulnerabilities. `npm audit` listed 7 moderate Next.js advisories (cache disclosure and poisoning with `use cache`, SVG bypass in image optimisation, HttpOnly cookie exposure on Edge routes, cross-client response injection when self-hosted), all fixed in 16.4.5+, plus a minimatch denial-of-service advisory in the ESLint tooling (dev only).

- `next` and `eslint-config-next` 16.4.3 → 16.4.6 (released 2026-11-09); `npm audit fix` moved `typescript-eslint` to 8.73.0 and its `minimatch` to 11.0.9.

**Evidence:**
- `npm audit`: 0 vulnerabilities (was 8 moderate).
- `npx tsc --noEmit` clean; `npx eslint src` 6 errors / 1 warning (baseline); `npm run build` OK on Next.js 16.4.6, no security warning.

### [x] P1-21 AI provider is a setting

Which service answers the scrutiny prompt becomes configuration, so the choice between Gemini, Vertex AI and an open model is made by measurement (P1-22) and the advocate's decision (P1-09), not by rewriting code. [ADR-0005](../decisions/0005-ai-provider-is-a-setting-chosen-by-measurement.md).

- `AI_PROVIDER` takes one of three values:
  - `gemini`: Gemini API key, as today.
  - `vertex`: the same Gemini models through Google Cloud Vertex AI. Region `VERTEX_LOCATION`, default Mumbai `asia-south1`; credentials from Application Default Credentials.
  - `openai_compatible`: any OpenAI-style chat API (NVIDIA's API catalog, Ollama, vLLM, llama.cpp). Settings `OPENAI_COMPAT_*`.
- One call policy for all three (`_run_with_policy`): retries on 503/429, the next model on timeout, 504 or 404, and a total time budget (P1-11).
- Answers from open models are cleaned before parsing: a reasoning model's `<think>` block and markdown fences are removed. Structured output is `json_schema`, `json_object` or `none` (`OPENAI_COMPAT_JSON_MODE`).
- Findings from a non-Gemini model are labelled `other_ai`, not `gemini` (P0-04). The UI shows them as "AI flag (draft)". The migration `20261129_phase1_ai_provider.sql` adds the value to the Postgres check constraint.
- Fail closed:
  - Production refuses to start with an unknown provider, invalid settings, or NVIDIA's free trial endpoint. Its terms forbid production use and confidential or personal data.
  - A provider that is not set up yet only turns the AI off ("rule checks only").
  - In production, an error body from the AI service is not logged, because it can echo document text.
- `/health/details` reports `ai_provider` and `ai_problem`.

**Evidence:**
- `tests/test_phase1_ai_providers.py`, 18 tests:
  - the OpenAI-compatible request and its labels;
  - `<think>` blocks and fences;
  - the JSON modes and the extra body;
  - 429 retry, 401 stop, 404 fallback;
  - unusable answers;
  - no error body in production logs;
  - Vertex client arguments;
  - settings problems, the production blocker and the trial endpoint;
  - health details.
- The existing Gemini fallback tests (`test_phase1_gemini_fallback.py`) pass unchanged.

### [~] P1-22 Scrutiny evaluation set v0 (fictional cases with answer keys)

Fictional case files are written in the style of the first real file and of Tamil Nadu documents. Each has an answer key:
- the findings a scrutinising advocate expects: `code` items the code checks must find, and `judgement` items only an AI or a person can find;
- findings that must not appear (false flags).

`python -m eval.scrutiny_eval` scores each engine. The engines are:
- rules only;
- Gemini and Vertex AI;
- Nemotron and other open models on NVIDIA's API catalog (fictional text only, as its trial terms require);
- any local OpenAI-compatible server.

The [eval README](../../backend/eval/README.md#scrutiny-evaluation-p1-22) has the details.

- Four cases, 10 code items, 6 judgement items, 1 negative control:
  - `flat-poa-cash`
  - `ec-mortgage-patta`
  - `tamil-deed-survey`
  - `clean-plot` (the negative control)
- The runner reports, per engine:
  - items found, and by whom (code or AI);
  - false flags;
  - warnings on the clean file;
  - AI flags not in the key, to read by hand;
  - AI quotes found word for word;
  - AI flags dropped by the grounding check as invented.
- The Tamil case found two gaps in the code checks, now fixed:
  - Tamil citations ("ஆவண எண் 2861/1996 ஆக பதிவு செய்யப்பட்ட கிரைய பத்திரம்") were not read. They are now read with the deed kind named after the number and the Tamil SRO name.
  - The Tamil covenant "எவ்வித அடமானமும் வில்லங்கமும் இல்லாதது" ("no mortgage or encumbrance") would have been flagged as a critical charge. Tamil negations are now recognised, but "விடுவிக்கப்படவில்லை" ("not released") still counts as a charge.

**Results 2026-11-29** (fictional cases; Gemini through the existing key):

| Engine | Model that answered | Code items | Judgement items | False flags | Warnings on the clean file | AI quotes word for word | Seconds (4 cases) |
|---|---|---|---|---|---|---|---|
| rules | — | 10/10 | 0/6 | 0 | 0 | — | 0.0 |
| gemini | `gemini-3.5-flash` (every case) | 10/10 | 3/6 | 0 | 0 | 8/8 | 389 |
| nemotron (reasoning off) | `nvidia/nemotron-3.5-super-vl-120b-a12b` | 10/10 | 3/6 | 0 | 0 | 21/21 | 54 |
| nemotron-think | `nvidia/nemotron-3.5-super-vl-120b-a12b` | 10/10 | 3/6 | 0 | 4 | 12/12 | 320 |
| nemotron-lightning | `nvidia/nemotron-3.5-lightning-30b-a3b` | 10/10 | 3/6 | 0 | 3 | 14/16 | 68 |
| gemma-12b | no answer (NVIDIA: HTTP 404, model not available to this account) | — | — | — | — | — | — |

- **Gemini found** the unreleased 2016 mortgage, the patta still in the settlor's name, and the patta's survey sub-division (212/5 against 212/4).
- **Gemini missed:**
  - stamp duty at 5% of the market value (7% in Tamil Nadu);
  - a witness living at the power agent's address;
  - the seal's "Total Page 6" against 5 pages in the copy.
- **On the clean file** it raised nothing.
- **Most of its other flags repeat the code checks.** The prompt does not ask for witness, stamp-duty or page-count checks; that is the next thing to change and measure.
- **`gemini-3.8-flash` (the default `GEMINI_MODEL`) did not answer on any case.** It returned 504 DEADLINE_EXCEEDED and 503 "high demand", as on 2026-11-07. Every answer came from the fallback `gemini-3.5-flash`. With the production budget (45 s per attempt, 100 s in total), the failed first attempt can leave too little time for the fallback, and the advocate then gets rule checks only.
  - **Changed on 2026-11-29:** `GEMINI_MODEL` now defaults to `gemini-3.5-flash`, with `gemini-3.8-flash` as the fallback.
  - A check run after the switch got no answer. `gemini-3.5-flash` answered 503 (high demand) after 42 s. Then both models answered 429: the key is on the Gemini API free tier, which allows 20 requests per model per day, and the day's runs had used them. A free-tier key also lets Google use the content to improve its products (ADR-0005). Production needs a key with billing on.

**Evidence:**
- `tests/test_phase1_scrutiny_eval.py`, 10 tests:
  - the cases are fictional and well-formed;
  - Tamil Nadu terms only;
  - a case not marked fictional is refused;
  - the matcher;
  - per case, the code checks find every `code` item with no false flag and nothing on the clean file;
  - an AI engine is scored end to end with a fake server (quotes, dropped flags, report).
- `tests/test_phase1_title_checks.py`, 3 new Tamil tests: a cited deed with its kind and SRO, the covenant not a charge, an unreleased mortgage still flagged.
- Full suite: 249 passed, 1 skipped, 1 failed. The failure is `test_live_supabase_jwks_cache`: the Supabase project host does not resolve in DNS today (also without these changes). Frontend: `tsc` clean, ESLint at baseline, build OK.

**Open models on NVIDIA's API, 2026-11-29** (same 4 fictional cases; NVIDIA's free trial):
- All three Nemotron runs found the same 3 judgement items as Gemini, and missed the same 3 (stamp duty, the witness, the page count).
- Nemotron with reasoning off matched Gemini on every column and was the fastest: about 14 s a case.
- Reasoning on was 6 times slower and no better. On the clean file it asked for adangal, A-register and TSLR extracts and for root title before 1991 (4 warnings).
- Lightning raised 3 warnings on the clean file, 2 of its quotes were not word for word, and it read the Tamil patta's house-site classification as a property-type mismatch.
- **New problem (ADR-0001): Nemotron and Lightning write "all clear" findings** at severity `info`, with no query.
  - Nemotron: "Title Continuity Established for 30 Years", "Patta Reflects Current Owner", "Property Tax Paid with No Arrears".
  - Nemotron wrote "30-Year Title Continuity Established" on `ec-mortgage-patta`, where the 1979 parent deed is not furnished and a 2016 mortgage is unreleased.
  - Lightning: "Encumbrance Certificate: Clean Title (Form 15)".
  - Gemini wrote none. The eval's `title-called-clear` pattern did not catch these wordings, so the table above does not count them.

**Still to do:**
- Count "all clear" findings in the eval, and tell the AI to report problems only; measure before and after.
- Prompt v2: witness relationships, stamp duty against 7%, page count against the registration seal.
- Gemma 12B: NVIDIA answered 404 for this account.

### [x] P1-23 Matter type: bank, individual or corporate client

- **Problem:** every case had to be a bank file. The advocate also takes work directly from individuals (a buyer checking a property before purchase, an owner wanting a title opinion) and from companies (developers, due diligence). For them, intake demanded a bank, branch and loan, and the queries, letter and report were addressed to a bank manager.
- **Change, backend:**
  - `cases.matter_type` (`bank`, `individual`, `corporate`; existing rows are `bank`) and `cases.client_role` (Prospective Purchaser, Owner / Vendor, Developer / Builder, Other). One list in `app/core/matters.py`, mirrored in `frontend/src/lib/matters.ts`. Migration `20261226_phase1_matter_type.sql`.
  - Intake: a bank matter still needs the bank. A client matter needs the client's name and role, and stores no bank, branch or loan even if sent. Survey number is optional for client matters (it can be confirmed in Check Values). The matter type is fixed at intake.
  - Report number `TVR/<year>/<id>` for client matters; bank matters keep `LSR/<bank>/<year>/<id>`.
  - Report PDF for a client matter: "Title Verification Report (Legal Opinion)", client and role instead of bank and loan, "Conditions before / after the transaction". The same five outcomes, with client wording (`_CLIENT_OPINION_CONCLUSIONS`): for a prospective purchaser the opinion adds "may purchase" or "advise … not to purchase"; for other roles it stops at the title. **The advocate must approve this wording before the first real client report.**
  - Letter PDF for a client matter: addressed to the client, "Verification of title documents", "Kindly furnish the above". File `Requirements_<case>.pdf`.
  - AI: bank matters get the P1-22 prompt **byte for byte** (`system_prompt_for`), so the evaluation still describes them. Client matters get the same prompt with two lines changed (no bank, queries to the client) and "Client:" instead of "Borrower:".
  - Code checks no longer say "Bank title scrutiny" or "Borrower to furnish"; their drafts read "Please furnish …" for any matter.
- **Change, frontend:** "Case Type" (Bank / Financial Institution, Individual Client, Corporate Client) at the top of New Case. The code and database keep the name `matter_type`; a short client form for individual / corporate matters. Every case header and list shows the bank, or "Individual client" / "Corporate client". Queries, scrutiny and report pages say "the client" instead of "the bank" for client matters; "Sent to Bank" shows as "Sent to Client" (stored value unchanged). Sidebar "Bank Queries" → "Queries".
- **Evidence:**
  - `tests/test_phase1_matter_type.py`, 17 tests: old payloads are bank matters; bank still required for bank matters; client matters need a role and store no bank fields; report numbers; PATCH rules; client report and letter have no bank wording; bank report and letter unchanged; opinion wording per outcome and role; bank prompt unchanged, client prompt has no bank; code-check text neutral.
  - Full suite 2026-12-26: 267 passed, 1 skipped. Frontend: `npx tsc --noEmit` clean; `npx eslint src` 6 errors / 1 warning (baseline). `npm run build` not run (the dev server was using `.next`).
  - Scrutiny evaluation not re-run: the bank prompt is unchanged (tested), and the evaluation cases are all bank matters. The client prompt still needs a measured run (P1-24).
  - Manual check still open: create one bank and one individual case in the browser, upload, run scrutiny, approve a query, download both PDFs.

### [ ] P1-24 Checklists per matter, property and document type; "what was checked" (needs the advocate)

The advocate's requirements differ per matter (bank or private client), property type (house site, flat, agricultural, inherited) and document type (sale deed, settlement, partition, EC, patta…). Extends P1-07.
- Store checklists as data: for each matter × property type, the documents required and the period (e.g. EC years); for each document type, the points to check. The missing-document and EC rules read them instead of fixed values.
- Show the advocate two lists per case: **problems found** (today's findings) and **checks run with no problem found**, e.g. "EC furnished for 01-01-1995 to 31-12-2024, no gaps", each naming the check, the documents it read, and what it could not read.
- **Only code checks may produce the second list.** The AI must never state that something is in order: in P1-22, Nemotron wrote "30-Year Title Continuity Established" on a file with a missing parent deed and an unreleased mortgage (ADR-0001). No list item says "clear", "verified" or "marketable"; the opinion stays the advocate's.
- Run the scrutiny evaluation with client-matter versions of the fictional cases.

### [ ] P1-20 AI on the first real file (after P1-09)

Once P1-09 allows it, run the same real file through the AI (Gemini scrutiny and Gemini OCR) and compare with the P1-18 table. Then add image-level checks for what OCR cannot see: endorsement roles (photos and thumb impressions), handwritten corrections, page count against the registration seal, stamp-paper values against 7% of the consideration. Until then, AI behaviour is tested on public samples and fictional text only.

## Inputs needed from the advocate

1. 5 anonymised past cases (documents, his queries, his LSR). Later 20–30.
2. Each bank's document checklist per property type, and its LSR format.
3. What the bank empanelment terms say about sending documents to cloud services (P1-09).
4. The formats he actually receives: TNREGINET EC PDFs (digital) or scans of printouts? Typed or handwritten deeds?
5. For individual and corporate clients (P1-23, P1-24): what he issues (opinion, report or letter), his checklist for them, and approval of the client opinion wording in `report_service._CLIENT_OPINION_CONCLUSIONS`.

## Phase log

- 2026-11-07 — Phase opened. Found 15 public TN sample documents and built the evaluation harness (P1-02). Baseline: RapidOCR reads 0% of Tamil terms; Tesseract `tam+eng` reads 65%. Fixed the Tamil EC period (P1-05). Found R-36 (meaningless OCR confidence on Tamil). Removed the landing-page claims (P1-01).
- 2026-11-07 — Gemini key added. Found R-38 (15 ms timeout: the AI never ran) and fixed it with retries and model fallback (P1-11). Gemini OCR on the public samples: 97% of Tamil terms, but it invents values in blurred fields (R-39); ADR-0004 proposed.
- 2026-11-07 — P1-04: Tamil-aware and garble-aware text-layer check, Tesseract `tam+eng` as the default OCR (Gemini optional, off), background reading, per-page provenance. Found and fixed R-40 (upload page invented document records) and R-41 (no .dockerignore). Found R-42 (code checks skipped when the AI answers) → P1-12.
- 2026-11-07 — P1-12: code checks run alongside the AI; Gemini structured output; no invented or displayed AI confidence (R-43). `gemini-3.8-flash` answered 504 on every scrutiny today; `3.5-flash` answered each time.
- 2026-11-07 — Checked the newly pasted `SUPABASE_SERVICE_ROLE_KEY`: it is the anon key (R-44). Fixed invented case data (R-45, R-46) as P1-13.
- 2026-11-07 — P1-06: Tamil Nadu document types and vocabulary across UI, AI prompt, rules and LSR; found and fixed R-47 (Tamil agricultural findings discarded), R-48 ("0 years traced"), R-49 (invented bank policy in templates).
- 2026-11-07 — P1-08: Tamil prints correctly in the LSR and bank letter (Hind Madurai, HarfBuzz shaping, modern letter forms); chamber place on reports.
- 2026-11-07 — P1-01, P1-02 and P1-05 merged to `main` at the owner's request; the rest of Phase 1 continues on `phase-1/tamil-nadu-real-data`.
- 2026-11-13 — P1-08 merged. P1-14 (blurred-scan check with draft legible-copy query) and P1-15 (no client data in browser storage, R-26) done on the branch.
- 2026-11-13 — P1-16: machine-read values with cross-check and a Check Values page; invention score in the eval. Branch pushed to GitHub for review. Cleared the anon key from `SUPABASE_SERVICE_ROLE_KEY` in the local `.env` (R-44).
- 2026-11-13 — P1-17: values outlined on scanned pages from Tesseract word positions; fixed the page image for image uploads.
- 2026-11-23 — P1-18: first real client file (processed locally, not committed) compared with a manual scrutiny; added title checks (cited documents, power of attorney, cash, flat/UDS, revenue records), honest document details, negation-aware charge rule, draft query on accept, fast OCR models (42 min → 61 s).
- 2026-11-23 — P1-19: Next.js 16.4.3 → 16.4.6 for 7 moderate advisories; `npm audit` clean. P1-20 planned (AI on the real file, after P1-09).
- 2026-11-29 — P1-22: Nemotron on NVIDIA's API matches Gemini on the 4 fictional cases (3/6 judgement items, 0 false flags) at about 14 s a case, but writes "all clear" findings (ADR-0001); Gemma 12B unavailable (404).
- 2026-11-29 — P1-21: AI provider is a setting (Gemini API, Vertex AI, OpenAI-compatible), ADR-0005. P1-22: scrutiny evaluation v0 on 4 fictional cases. Rules 10/10 code items; Gemini 3/6 judgement items, 0 false flags. Fixed Tamil citations and Tamil covenants in the code checks. `gemini-3.8-flash` still unavailable (504/503).
- 2026-12-26 — P1-23: matter type (bank, individual, corporate client). Client matters need no bank or loan, get a title verification report (TVR) and a letter addressed to the client; the bank prompt is unchanged. 17 tests. P1-24 planned: checklists per matter, property and document type, and a code-only list of checks run with no problem found.
