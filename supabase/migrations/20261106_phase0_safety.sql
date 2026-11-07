-- ==============================================================================
-- LSR Platform — Phase 0 safety migration
-- Migration: 20261106_phase0_safety.sql
-- Tasks: P0-02 (Opinion Pending), P0-04 (detection source, Other Observation)
-- Decisions: docs/decisions/0002-opinion-pending-and-sign-gate.md
--
-- Apply BEFORE deploying the Phase 0 backend.
--
-- CHECK constraints are added NOT VALID: they apply to new and updated rows
-- immediately but do not fail on old rows. Before this phase the API accepted
-- any string, so old rows may hold other values. To finish:
--   1. Run the two SELECTs at the bottom and fix any rows by hand
--      (do NOT rewrite the opinion of a signed report without the advocate).
--   2. Run the VALIDATE CONSTRAINT statements.
-- ==============================================================================

BEGIN;

-- P0-02: reports start as 'Opinion Pending'; the advocate must choose an opinion.
ALTER TABLE public.lsr_reports DROP CONSTRAINT IF EXISTS lsr_reports_opinion_outcome_check;
ALTER TABLE public.lsr_reports
    ADD CONSTRAINT lsr_reports_opinion_outcome_check CHECK (opinion_outcome IN (
        'Opinion Pending',
        'Clear and Marketable Title',
        'Clear with Pre-Disbursement Conditions',
        'Defective Title - Unfit for Mortgage',
        'Awaiting Critical Query Resolution'
    )) NOT VALID;
ALTER TABLE public.lsr_reports ALTER COLUMN opinion_outcome SET DEFAULT 'Opinion Pending';

-- P0-04: unknown AI categories are stored as 'Other Observation', not 'Chain of Title Break'.
ALTER TABLE public.scrutiny_findings DROP CONSTRAINT IF EXISTS scrutiny_findings_category_check;
ALTER TABLE public.scrutiny_findings
    ADD CONSTRAINT scrutiny_findings_category_check CHECK (category IN (
        'Chain of Title Break',
        'Missing Mandatory Document',
        'Boundary Mismatch',
        'Name Variation / Identity',
        'Encumbrance / Charge',
        'Tax / Revenue Default',
        'Stamp Duty & Registration',
        'Other Observation'
    )) NOT VALID;

-- P0-04: record which engine produced each finding. Existing rows are 'legacy'
-- because we cannot tell whether Gemini or the rule engine produced them.
ALTER TABLE public.scrutiny_findings
    ADD COLUMN IF NOT EXISTS detection_source VARCHAR(30) NOT NULL DEFAULT 'legacy';
ALTER TABLE public.scrutiny_findings DROP CONSTRAINT IF EXISTS scrutiny_findings_detection_source_check;
ALTER TABLE public.scrutiny_findings
    ADD CONSTRAINT scrutiny_findings_detection_source_check
    CHECK (detection_source IN ('gemini', 'rule_engine', 'advocate', 'legacy'));

-- Findings written by the advocate are known.
UPDATE public.scrutiny_findings SET detection_source = 'advocate'
WHERE is_ai_generated = false AND detection_source = 'legacy';

COMMIT;

-- ------------------------------------------------------------------------------
-- Follow-up (run manually after reviewing the results):
--
-- SELECT id, case_id, opinion_outcome, is_signed FROM public.lsr_reports
-- WHERE opinion_outcome NOT IN ('Opinion Pending', 'Clear and Marketable Title',
--   'Clear with Pre-Disbursement Conditions', 'Defective Title - Unfit for Mortgage',
--   'Awaiting Critical Query Resolution');
--
-- SELECT id, case_id, category FROM public.scrutiny_findings
-- WHERE category NOT IN ('Chain of Title Break', 'Missing Mandatory Document',
--   'Boundary Mismatch', 'Name Variation / Identity', 'Encumbrance / Charge',
--   'Tax / Revenue Default', 'Stamp Duty & Registration', 'Other Observation');
--
-- ALTER TABLE public.lsr_reports VALIDATE CONSTRAINT lsr_reports_opinion_outcome_check;
-- ALTER TABLE public.scrutiny_findings VALIDATE CONSTRAINT scrutiny_findings_category_check;
-- ------------------------------------------------------------------------------
