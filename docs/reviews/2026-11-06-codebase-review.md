# Codebase Review — 6 Nov 2026

Scope: the whole `lsr-platform` repo at commit `c6b3b3c`, compared with the agreed product plan ([../PRODUCT.md](../PRODUCT.md)).
Method: read every source file; ran the backend suite (60 passed, 1 failed: an integration test needing live Supabase credentials); reproduced the most serious bugs by calling the real code.

## Summary

The team built a clean skeleton of Module A: case → upload → AI flags → advocate review → bank queries → LSR PDF. Three structural problems: it targets **Karnataka, not Tamil Nadu**; the AI is **one prompt plus a keyword fallback**, not an extract-and-cross-check pipeline; and **Module B does not exist**. Several code paths write legal statements nobody verified.

Worth keeping: monorepo layout, ES256/JWKS token validation, per-endpoint ownership checks returning 404, upload validation (magic bytes, size, path traversal), preserving advocate decisions on re-runs, the evidence-grounding idea, signed-report locking, the split-screen evidence viewer.

## Findings

Severity: **H** high (legal, security or data-loss risk) · **M** medium · **L** low. "Repro" means confirmed by running the code.

| ID | Sev | Finding | Evidence | Fixed in |
|---|---|---|---|---|
| R-01 | H | Built for Karnataka (98 references: Khata, RTC, BBMP, "High Court of Karnataka", Bengaluru); zero Tamil Nadu terms | `frontend/src/lib/mock-data.ts`, report page, prompts, migration seed | P0-01 (report text), P1-06 (rest) |
| R-02 | H | OCR trigger counts only `a-zA-Z0-9`, so a clean Tamil PDF is sent to RapidOCR and its text is destroyed (73 Tamil chars → `'0W9D0 66w.  6T6142/'`). **Repro** | `backend/app/services/pdf_service.py:63` | Phase 1 |
| R-03 | H | Grounding filter treats "patta" as a hallucination keyword and discards "Patta not furnished" findings. **Repro** | `backend/app/services/ai_scrutiny_service.py:251` | P0-12 |
| R-04 | M | AI is a single Gemini call, 15 s timeout, thinking disabled; no extraction, classification or chain-of-title data | `ai_scrutiny_service.py:122,145` | Phase 2 |
| R-05 | H | Silent fallback to the rule engine (findings still look like AI); unknown categories become "Chain of Title Break"; unmatched findings are pinned to the first document | `ai_scrutiny_service.py:164,169` | P0-04 |
| R-06 | H | Rule engine reports a 5-year EC as "30-Year … Verification … verified" with made-up evidence. **Repro** | `ai_scrutiny_service.py:368` | P0-03 |
| R-07 | H | LSR PDF prints "valid, marketable, and eligible for … mortgage" whatever opinion is chosen, including "Defective Title". The report page certification is hardcoded the same way. **Repro** | `backend/app/services/report_service.py:168`; report page | P0-01 |
| R-08 | H | Empty report sections are filled with claims ("Continuous 30-year Form 15 search inspected"); every new case is preset to "Clear with Pre-Disbursement Conditions" | `backend/app/api/v1/reports.py`, `cases.py` | P0-01, P0-02 |
| R-09 | M | Confidence is always 0.96; a missing document date becomes today's date | `backend/app/api/v1/documents.py:115,121` | P0-10 |
| R-10 | M | "DIGITALLY SIGNED & CERTIFIED" with no digital signature behind it | `report_service.py`, report page | P0-01 |
| R-11 | H | A query's "approved" text is filled with the AI draft at creation; the copied bank letter includes Draft and Waived queries | `backend/app/api/v1/queries.py:96`; queries page | P0-05 |
| R-12 | M | Fake features: Team page (hardcoded members in localStorage), Activity page claims a "cryptographically timestamped audit log", templates live only in the browser, an artificial 1.2 s delay, forgot/reset password only simulate success | team, activity, templates, scrutiny, forgot/reset-password pages | P0-11 (templates: Phase 1) |
| R-13 | H | Isolation is per advocate, not per chamber; `tenant_id` defaults to `"chamber-001"` and is never used; no roles; case numbers unique across all customers; no audit table | `backend/app/core/security.py:188` | Phase 3 |
| R-14 | M | Schema defined in two places (startup `create_all` and two conflicting migrations) | `backend/app/db/init_db.py:22`, `supabase/migrations/` | Phase 3 |
| R-15 | H | Production sets `ENVIRONMENT`, the code reads `APP_ENV`, so production runs with DEBUG on; registration then returns the email-confirmation link (verification bypass) and logs it. **Repro** | `docker-compose.yml:11`, `backend/app/core/config.py:17-18`, `backend/app/api/v1/auth.py:83,89` | P0-06 |
| R-16 | H | Login JWT passed as `?token=` in URLs (logs, history, referrers) | `backend/app/core/security.py:92`, `frontend/src/lib/api.ts:996`, scrutiny and documents pages | P0-07 |
| R-17 | L | Real Supabase project URL hardcoded as a default | `config.py:30` | P0-06 |
| R-18 | M | Two identical "CONFIDENTIAL" architecture PDFs publicly served from `frontend/public/` | `frontend/public/*.pdf` | P0-09 |
| R-19 | H | Failed Supabase upload silently writes to local disk (wiped on Render restarts); empty `DATABASE_URL` silently uses SQLite; a missing file is served as a blank fake PDF; DB init errors are logged and ignored | `storage_service.py`, `session.py:37`, `documents.py`, `main.py` | P0-08 |
| R-20 | M | Documents go to the Gemini API with no India-region or retention guarantee | `ai_scrutiny_service.py` | Phase 1 decision |
| R-21 | M | OCR and AI run inside the web request (timeouts on large files) | `documents.py`, `scrutiny.py` | Phase 2 |
| R-22 | M | No bank-ready query letter; no supplementary-document re-check loop | queries page | P0-05 (letter), Phase 2 (loop) |
| R-23 | H | Module B (GPS / field tracking) does not exist | — | Phase 4 |
| R-24 | M | Tests prove plumbing only (English Bangalore fixtures); no evaluation set from real cases | `backend/tests/` | Phase 1 |
| R-25 | L | README says lint passes; ESLint reports 7 errors / 2 warnings | `README.md` | Later |

## Addendum — found during Phase 0

| ID | Sev | Finding | Evidence | Fixed in |
|---|---|---|---|---|
| R-26 | M | Case data (cases, findings, queries, reports, extracted text snippets) is cached in browser `localStorage`, so confidential client data persists on shared office computers | `frontend/src/context/case-context.tsx` (`saveState`) | Phase 3 |
| R-27 | H | The frontend showed actions as done when the server refused them: local signing and unsigning, local queries with pre-approved text, ignored query-status errors, and local-only findings. It also invented a draft report whose fabricated conditions could be written to the database when a finding was accepted | `frontend/src/context/case-context.tsx` | P0-01, P0-02, P0-05 |
| R-28 | M | Manual findings sent a made-up document id (`doc-manual`), which breaks the foreign key on PostgreSQL; the document link was not checked against the case | scrutiny page, `backend/app/api/v1/scrutiny.py` | P0-04 |
| R-29 | L | The test suite was order-dependent: tables were created only as a side effect of an earlier test starting the app | `backend/tests/conftest.py` | P0 (session fixture) |
| R-30 | L | `test_database.py` leaves an empty `backend/lsr_local.db`; `backend/storage/` (local uploads) was not git-ignored | tests, `.gitignore` | `.gitignore` in P0-08; DB artifact: Later |
| R-31 | M | Report PDF generation crashed on advocate text containing `&` or `<` (unescaped ReportLab markup) | `report_service.py` | P0-01 |
| R-32 | L | Template edits showed "Template Saved" but lived only in memory | `case-context.tsx` | P0-11 |
| R-33 | L | The frontend Supabase client also hardcoded the real project URL | `frontend/src/lib/supabase.ts` | P0-06 |
| R-34 | M | "Clean Title Verified" was shown for any case with no pending flags (even with no documents); "Identity Verified" was a static badge | dashboard, scrutiny list, profile page | P0-11 |
| R-35 | M | The public landing page still claims "verified page citations", "Certified LSR Generation", "digital advocate sign-off", "Bank-Standard 30-Year Chain Scrutiny" and "Statutory Advocate Opinion Standards". None of these are true yet (see ADR-0001). Found during the first local run | `frontend/src/app/page.tsx:87-156` | P1-01 |
| R-36 | H | OCR confidence is meaningless on Tamil scans: RapidOCR has no Tamil model, outputs Latin/Chinese junk, and reports 0.66–0.98 confidence on it. Phase 0 started showing this "measured" confidence | `backend/eval` baseline, 2026-11-07 | P1-04 |
| R-37 | M | The Phase 0 EC rule did not recognise Tamil EC periods ("<date> (முதல்) <date> வரை") and reported them unreadable | `ai_scrutiny_service.find_ec_period` | P1-05 |
| R-38 | H | The Gemini client timeout was `15.0`, which google-genai reads as **milliseconds**: every AI call failed in under 0.1 s, so the AI path never ran in any environment. Before Phase 0 the rule-engine fallback was shown as AI output. No retry or second model on 503/504 | `ai_scrutiny_service._call_gemini_api` (old line 208) | P1-11 |
| R-39 | H | Vision-model OCR (Gemini) writes plausible values where the image is blurred or half-visible: an invented extent, a guessed survey subdivision and year, an altered village name, on 5 public samples | `backend/eval` run, 2026-11-07 | ADR-0004 (proposed), P1-03/P1-04 |
| R-40 | H | The documents page invented document records. When the server upload failed, it still added the file locally with a random registration number, a random page count, a fake "indexed" snippet, "Review Ready" at 95%, and a success toast. Even on success it kept a local copy under a made-up id. The registration number, SRO and date fields were never sent to the server. Every document showed "EXTRACTED · Ready", even failed ones | `frontend/src/app/cases/[caseId]/documents/page.tsx`, `addDocumentsToCase` in `case-context.tsx` | P1-04 |
| R-41 | M | No `.dockerignore`: a local Docker build copied `backend/.env` (API keys), the local database and uploaded files into the image | `backend/Dockerfile`, `frontend/Dockerfile` | P1-04 |
| R-42 | M | Deterministic checks (EC period, missing documents) run only when the AI fails. When Gemini answers, a short EC is flagged only if the model notices it | `ai_scrutiny_service.analyze_case_documents` | P1-12 |
| R-43 | M | No output schema for Gemini: the model chose its own field names, so findings were titled "Discrepancy #1". A missing AI confidence defaulted to an invented 0.95, shown as "AI confidence: 95%" | `ai_scrutiny_service._parse_gemini_findings`, scrutiny page | P1-12 |
| R-44 | M | A wrong `SUPABASE_SERVICE_ROLE_KEY` (the anon key, which sits next to it in the dashboard) was accepted silently; uploads then failed with only "HTTP 4xx" | `storage_service.py` | P1-13 |
| R-45 | H | When the server could not create a case, the browser created a local-only case with a made-up number and showed "Case Created"; uploads to it failed | `addCase` in `case-context.tsx` | P1-13 |
| R-46 | H | Blank intake fields were filled with invented values (boundaries "As per deed / Road / Adjacent Property", "Main Branch", "To be sanctioned"), which reached the AI prompt, the boundary check and the printed LSR. Case numbers hardcoded 2026 | `cases/new/page.tsx`, `cases.py`, `report_service.py` | P1-13 |
| R-47 | M | The filter that discards AI findings about agricultural land unless the documents mention it knew only English (and Karnataka) words, so valid findings on Tamil documents saying நன்செய் / புன்செய் were discarded | `ai_scrutiny_service._verify_and_ground_finding` | P1-06 |
| R-48 | M | With no readable deed date, the fallback rule reported "30-Year Chain Continuity Deficit (0 Years Traced)" and cited the "earliest verified deed"; years in file names like `Sale_Deed_2016.pdf` were missed | `ai_scrutiny_service._execute_rule_engine` | P1-06 |
| R-49 | M | The templates page presented an invented "State Bank of India — Standard" policy with Karnataka documents (e-Khata, BBMP/BDA) | `frontend/src/lib/mock-data.ts` | P1-06 |
