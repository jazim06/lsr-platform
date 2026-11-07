# Roadmap

Source of the plan: [reviews/2026-11-06-codebase-review.md](reviews/2026-11-06-codebase-review.md). Finding IDs (`R-xx`) refer to that review.

| Phase | Goal | Status | Plan |
|---|---|---|---|
| 0 | Stop the bleeding: remove unsafe, false and insecure behaviour | **Merged 2026-11-07**; manual UI check (P0-13) and R-35 still open | [phase-0](phases/phase-0-stop-the-bleeding.md) |
| 1 | Tamil Nadu + real data: OCR that reads Tamil, TN document types, bank checklists, evaluation set | **In progress**: P1-01, P1-02, P1-05 merged; P1-04, P1-06, P1-11, P1-12, P1-13 done; P1-03 measured (Gemini 97% Tamil, invents values: ADR-0004 proposed) | [phase-1](phases/phase-1-tamil-nadu-real-data.md) |
| 2 | Rebuild the AI as a pipeline: classify → extract → cross-check → draft, with background jobs | Not started | — |
| 3 | Chamber and SaaS basics: organisations, roles, audit log, one schema source, India-region hosting | Not started | — |
| 4 | Module B: field-staff GPS tracking and custody log | Not started | — |

## Phase 0 — Stop the bleeding (2–3 days)

**Exit criteria:** no code path writes a legal statement nobody verified; nothing reaches the bank without advocate approval; production config, auth and storage fail closed; the six reproduced bugs from the review stay fixed under tests.

## Phase 1 — Tamil Nadu and real data (1–2 weeks)

- Collect 5, then 20–30, anonymised past cases from the advocate (documents in, his queries and LSR out) → evaluation set. (R-24)
- OCR comparison on his real scans: Google Document AI, Gemini/Claude vision on page images, PaddleOCR, Surya. Pick on measured accuracy. (R-02)
- Fix the OCR trigger (count any letters, never overwrite a good text layer, 300 DPI). Uploaded JPEG/PNG/TIFF images are already OCR'd through PyMuPDF; include them in the OCR comparison.
- TN document types and terms throughout; bank × property-type checklists stored in the database and used by the backend. (R-01)
- Tamil font in generated PDFs; chamber "place" field for the report.
- Decide the AI data-residency question with the advocate (bank agreements). (R-20)

**Exit:** on the evaluation set, Tamil pages are readable and the missing-document checklist matches the advocate's real queries for the agreed share of cases.

## Phase 2 — AI pipeline (3–4 weeks)

Classify each page → extract typed fields per document type → code-based checks (chain-of-title graph, survey/extent/boundary consistency, EC coverage, open mortgages, Tamil-aware name matching) → LLM only for judgment, always with citations → checklist gaps → query drafts. Background jobs with progress; one swappable model interface; evaluation run on every release; supplementary-document loop (bank documents arrive → re-check → query resolved). (R-04, R-21, R-22)

## Phase 3 — Chamber and SaaS basics (≈2 weeks, can overlap)

Organisations and roles (advocate, junior, clerk, field staff); append-only audit log; one migration system; case numbers unique per organisation; India-region hosting; stop caching client data in browser `localStorage`. (R-13, R-14, R-26)

## Phase 4 — Module B (3–4 weeks)

Trips tied to cases, mobile app with GPS during trips only, geofenced check-in with photo and OTP handover, alerts, custody log, staff consent policy. (R-23)

## Later (unscheduled)

- Real digital signatures (DSC) on LSRs.
- Online cross-verification of EC and patta where portals allow it.
- Query codes stay unique after a query is deleted (currently count-based).
- Merge the five copies of `get_authorized_case` into one dependency.
- Fix the 7 pre-existing ESLint errors and the outdated README milestones.
- Rename the auto-added "Advocate Condition: Resolution of …" text that accepting a finding writes into the report.
- `test_database.py` should use a temp file instead of creating `backend/lsr_local.db`. (R-30)
- Tamil-capable font in generated PDFs (ReportLab currently uses Helvetica). Listed in Phase 1; noted here so it is not lost.
