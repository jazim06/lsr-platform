# Phase 0 — Stop the Bleeding

- **Branch:** `phase-0/stop-the-bleeding`
- **Started:** 2026-11-06 · **Status:** merged to `main` on 2026-11-07 at the owner's request; manual UI check (P0-13) still open
- **Goal:** remove behaviour that is legally unsafe, false, or insecure, without starting the larger rebuilds of Phases 1–3.
- **Exit criteria:** see [ROADMAP.md](../ROADMAP.md#phase-0--stop-the-bleeding-23-days).

## Results against baseline

| Check | Before Phase 0 | After Phase 0 |
|---|---|---|
| Backend `pytest -q` | 60 passed, 1 failed | **113 passed, 2 skipped** (the 2 are opt-in live-Supabase integration tests) |
| `npx tsc --noEmit` | clean | clean |
| `npx eslint src` | 7 errors, 2 warnings | **6 errors, 1 warning**; all pre-existing, none new |
| `npm run build` | not run | succeeds |
| Review reproductions (`R-02, R-03, R-06, R-07, R-15`) | 6 of 6 reproduced | **4 fixed**; the 2 Tamil-OCR reproductions (R-02) remain by plan, in Phase 1 |

Commands: backend tests run with `DATABASE_URL=sqlite:///<tmp>/test.db GEMINI_API_KEY= pytest -q` from `backend/`.

## Out of scope (and where it goes)

| Not in Phase 0 | Goes to |
|---|---|
| OCR replacement, Tamil OCR | Phase 1 |
| Tamil Nadu bank checklists and template content | Phase 1 (needs the advocate's input) |
| AI pipeline rebuild, background jobs | Phase 2 |
| Organisations, roles, audit log, one schema source, browser data caching (R-26) | Phase 3 |
| Module B | Phase 4 |
| Pre-existing lint errors, duplicated `get_authorized_case`, query-code reuse | Roadmap "Later" |

## Tasks

### [x] P0-00 Development workflow and documentation

- **Change:** `CLAUDE.md`, `AGENTS.md`, `docs/` (product, roadmap, workflow, review, ADRs, this file), `CHANGELOG.md`.
- **Evidence:** files on the branch.

### [x] P0-01 The report says only what the advocate chose and wrote

- **Problem:** R-07, R-08, R-10, part of R-01.
- **Change:**
  - The conclusion follows the selected outcome. The API serves it as `opinionConclusion`, and the UI and PDF use the same text.
  - No invented fallback narratives.
  - Empty sections print `[Not yet written by the advocate]`.
  - The PDF prints every editable section.
  - The letterhead comes from the chamber profile.
  - "Approved for issue by the advocate on <date>" plus a signature line replaces "Digitally signed".
  - "Doc No. not detected" replaces "Unregistered".
  - Advocate text is escaped, so `&` and `<` no longer crash the PDF.
  - The page size is A4.
  - The frontend no longer invents a draft report locally.
- **Evidence:** `tests/test_phase0_report.py`:
  - `test_pdf_conclusion_follows_selected_opinion` (5 outcomes)
  - `test_new_case_report_is_pending_and_empty`
  - `test_pdf_marks_unwritten_sections_and_draft_status`
  - `test_pdf_prints_every_section_the_advocate_wrote`
  - `test_advocate_text_with_markup_characters_renders`
  - `test_no_karnataka_or_false_signature_wording_in_report_code`

  All pass. Manual UI check pending (P0-13).

### [x] P0-02 No preset opinion; signing needs an opinion

- **Problem:** R-08. Decision: [ADR-0002](../decisions/0002-opinion-pending-and-sign-gate.md).
- **Change:**
  - `Opinion Pending` outcome added, via migration `20261106_phase0_safety.sql`.
  - New cases start pending, with no narratives or conditions.
  - Signing returns 400 while pending or while the narrative is empty.
  - Opinion values are validated (422).
  - The sign button is disabled, with the reason shown.
  - The frontend no longer signs or unsigns locally when the server refuses.
- **Evidence:** `test_sign_blocked_while_opinion_pending`, `test_sign_blocked_without_flow_of_title`, `test_sign_succeeds_after_opinion_and_narrative`, `test_unknown_opinion_value_rejected`; `test_qa_suite.test_sec_07` updated to choose an opinion before signing. All pass.

### [x] P0-03 The EC rule reads the EC period instead of claiming "verified"

- **Problem:** R-06.
- **Change:** `find_ec_period()` reads numeric and month-name day-first dates, plus year-only ranges. Consecutive ECs are joined and gaps reported. Coverage is compared with `REQUIRED_EC_YEARS = 30`, the matched text is quoted, and the query asks for the exact missing period.
- **Evidence:** `tests/test_phase0_scrutiny.py`:
  - `test_short_ec_is_a_warning_with_a_query_for_the_missing_period`
  - `test_thirty_year_ec_is_info_and_never_says_verified`
  - `test_consecutive_ecs_are_joined`
  - `test_gap_between_ecs_is_reported`
  - `test_unreadable_ec_period_asks_for_a_manual_check`
  - `test_ec_period_formats`
  - `test_rule_engine_never_says_verified`

  All pass.

### [x] P0-04 Findings say where they came from

- **Problem:** R-05.
- **Change:**
  - New `detection_source` column (migration), exposed as `detectionSource`.
  - Unknown AI categories become `Other Observation`; unmatched AI findings stay unlinked.
  - Evidence is a quote or empty, never the description restated.
  - The UI shows a source label and a "rule checks only" banner, and shows AI confidence for AI flags only.
  - Manual findings link only to a document of the same case.
- **Evidence:** `test_rule_engine_findings_are_labelled`, `test_gemini_findings_labelled_unknown_category_mapped_and_unmatched_doc_not_pinned`, `test_api_persists_detection_source`. All pass. UI labels and banner: manual check pending (P0-13).

### [x] P0-05 Advocate approval gate for bank queries, and a bank letter PDF

- **Problem:** R-11, part of R-22. Decision: [ADR-0002](../decisions/0002-opinion-pending-and-sign-gate.md).
- **Change:**
  - The `apply_query_update()` gate.
  - New endpoint `GET /api/v1/cases/{id}/queries/letter.pdf`.
  - The copied text and the PDF contain approved and sent queries only.
  - "Sent to Bank" can't be selected before approval; sent or closed queries can't be edited.
  - The frontend shows only server-confirmed statuses.
- **Evidence:** all 10 tests in `tests/test_phase0_queries.py` pass. Letter button and status select: manual check pending (P0-13).

### [x] P0-06 Production config is really production

- **Problem:** R-15, R-17. Decision: [ADR-0003](../decisions/0003-fail-closed-infrastructure-and-header-only-auth.md).
- **Change:**
  - `ENVIRONMENT` is an alias of `APP_ENV`.
  - `DEBUG` defaults to off and is forced off in production.
  - The confirmation link is returned only in development and never logged.
  - No hardcoded Supabase URL in the backend or the frontend client.
  - Deploy files use `APP_ENV`.
- **Evidence:** `tests/test_phase0_config_auth.py` (6 tests, including the production, staging and development link cases). All pass. The live-JWKS and registration integration tests are now skipped unless Supabase credentials are set.

### [x] P0-07 Tokens only in the Authorization header

- **Problem:** R-16.
- **Change:**
  - The backend `token` query parameter is removed.
  - Frontend `fetchAuthenticatedBlobUrl()` and `downloadAuthenticatedFile()` are used by the report download, the letter download, the scrutiny viewer and pop-out, and the document preview.
- **Evidence:** `test_qa_suite.test_sec_03_query_token_rejected_header_token_accepted`, `test_phase0_config_auth.test_query_string_token_is_not_accepted`. `grep -rn "token=" frontend/src` → no matches. Manual check of the viewer and downloads pending (P0-13).

### [x] P0-08 Fail closed on storage and database

- **Problem:** R-19.
- **Change:**
  - `StorageUnavailableError`: configured Supabase either succeeds or the upload returns 503. Nothing is written locally and no document row is created.
  - Local disk is allowed in development only.
  - A missing file returns 404 instead of a blank PDF.
  - Production refuses SQLite, and startup errors are re-raised in production.
  - `backend/storage/` is git-ignored.
- **Evidence:** all 7 tests in `tests/test_phase0_storage.py` pass.

### [x] P0-09 Confidential architecture PDFs out of the public folder

- **Problem:** R-18.
- **Change:** one copy moved to `docs/architecture/LSR_Architecture_v1.0_2026-11.pdf` (marked outdated); the duplicate deleted; `.gitignore` updated.
- **Evidence:** `frontend/public/` holds only SVGs; no references to the PDFs remain in `frontend/src`.

### [x] P0-10 No invented document values

- **Problem:** R-09.
- **Change:**
  - Page confidence is measured: text layer = 1.0, OCR pages = the mean RapidOCR score, unreadable = 0.0.
  - The date stays `Not detected` instead of becoming today.
  - Failed extraction is marked `Failed` with confidence 0.
  - Unreadable bytes are no longer reported as OCR'd.
- **Evidence:** all 6 tests in `tests/test_phase0_documents.py` pass.

### [x] P0-11 Honest UI

- **Problem:** R-12, plus R-32 and R-34 found during the work.
- **Change:**
  - The Team page shows only the signed-in advocate, and invites are disabled.
  - "Activity & Audit / Immutable Ledger / cryptographically timestamped" → "Recent Activity", with a note that it is not an audit log.
  - The 1.2 s delay is removed; the scrutiny toast no longer claims to verify the chain.
  - Forgot and reset password call Supabase (`resetPasswordForEmail`, `updateUser`).
  - The templates page says "preview only, not used, not saved", and its toast no longer says "saved".
  - "Clean Title Verified" → "No Open Flags"; "Identity Verified" → "Printed on your reports".
  - The report disclaimer is reworded.
- **Evidence:** `grep -rniE "digitally|cryptograph|immutable ledger|title verified|identity verified|bengaluru" frontend/src` → no matches. `tsc` clean. ESLint 6/1, below the 7/2 baseline. Manual check pending (P0-13).

### [x] P0-12 The grounding filter keeps missing-document findings

- **Problem:** R-03.
- **Change:**
  - Missing-document findings skip the keyword filter.
  - "patta" is removed from the hallucination keywords.
  - The prompt now allows missing patta, chitta, adangal or FMB to be reported.
- **Evidence:** `test_missing_patta_finding_is_kept` and the existing `test_ai_hallucination_discarded_when_agricultural_demarcation_absent` both pass.

### [ ] P0-13 Manual UI verification pass

Run the app against a Supabase project with a test advocate account and sample (non-client) PDFs, then tick each item:

- [ ] Report page: a new case shows "Opinion Pending" and the empty-section placeholders. Approve is disabled with its reason, and works after choosing an opinion and writing the narrative. The downloaded PDF matches the screen.
- [ ] Queries page: a new query shows "Draft wording — not approved". "Sent to Bank" is disabled until approved. "Copy Approved Queries" and "Bank Letter (PDF)" include only approved queries. Editing an approved query returns it to Draft.
- [ ] Scrutiny page: the PDF viewer loads (header auth), and "Pop Out" opens. With no Gemini key: "Rule check" labels, the amber "AI analysis was unavailable" banner, and no confidence percentage shown.
- [ ] Documents page: the preview loads, and "Open Original PDF" works.
- [ ] Forgot password sends a real email; the link opens `/reset-password` and the new password works.
- [ ] Team, Activity and Templates pages show the new, honest wording.
- [ ] A server refusal (e.g. signing while pending, via a second tab) shows a warning toast and no false success.

## Found during Phase 0

Recorded in the [review addendum](../reviews/2026-11-06-codebase-review.md#addendum--found-during-phase-0): R-26 to R-34. Fixed here: R-27 to R-29, R-31 to R-34. Deferred: R-26 (Phase 3), R-30 (Later).

## Operator notes for release

1. Apply `supabase/migrations/20261106_phase0_safety.sql` **before** deploying the backend. Then run its follow-up SELECTs and `VALIDATE CONSTRAINT`.
2. Set `APP_ENV=production` (`ENVIRONMENT=production` also works), `DATABASE_URL` (PostgreSQL), `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` on the backend. The backend now refuses to start in production without PostgreSQL.
3. Set `NEXT_PUBLIC_SUPABASE_URL` for the frontend build; there is no hardcoded fallback any more.
4. In Supabase → Authentication → URL configuration, add `https://<frontend-domain>/reset-password` to the redirect URLs.
5. Delete any local `backend/lsr_local.db` after pulling (schema change).
6. Existing reports keep their opinion; only new cases start as `Opinion Pending`. Existing findings show as "Earlier flag (source not recorded)".

## Phase log

- 2026-11-06 — Phase opened; baseline recorded; docs and spec written (P0-00).
- 2026-11-06 — P0-01 to P0-12 implemented with tests. Backend 113 passed / 2 skipped; frontend `tsc` clean, ESLint 6/1, build OK. Found R-26 to R-34 during the work. P0-13 (manual UI pass) open.
- 2026-11-07 — First local run on an Intel Mac: found the PyMuPDF source-build trap (CLAUDE.md now says `pip install --prefer-binary`) and R-35 (false claims on the landing page, open). Re-ran checks in `backend/.venv`: 113 passed / 2 skipped, `tsc` clean. Merged to `main` with P0-13 open; the owner runs it against the local stack.
