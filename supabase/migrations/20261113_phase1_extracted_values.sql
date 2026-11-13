-- ==============================================================================
-- LSR Platform — Phase 1: machine-read values the advocate confirms
-- Migration: 20261113_phase1_extracted_values.sql
-- Task: P1-16 (ADR-0004)
-- Apply BEFORE deploying the P1-16 backend. New table only.
-- ==============================================================================

BEGIN;

CREATE TABLE IF NOT EXISTS public.extracted_values (
    id VARCHAR(36) PRIMARY KEY,
    case_id VARCHAR(36) NOT NULL REFERENCES public.cases(id) ON DELETE CASCADE,
    document_id VARCHAR(36) NOT NULL REFERENCES public.documents(id) ON DELETE CASCADE,
    page_number INTEGER NOT NULL,
    kind VARCHAR(30) NOT NULL CHECK (kind IN ('date', 'survey_number', 'document_number', 'patta_number', 'extent')),
    value VARCHAR(255) NOT NULL,
    context TEXT,
    engine VARCHAR(30) NOT NULL,
    crosscheck VARCHAR(20) NOT NULL CHECK (crosscheck IN ('exact', 'agrees', 'disagrees', 'single_engine')),
    status VARCHAR(20) NOT NULL DEFAULT 'unconfirmed' CHECK (status IN ('unconfirmed', 'confirmed', 'corrected')),
    corrected_value VARCHAR(255),
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_extracted_values_case ON public.extracted_values(case_id);
CREATE INDEX IF NOT EXISTS idx_extracted_values_document ON public.extracted_values(document_id);

-- The backend uses the service role; no client access (same lockdown as the other tables).
ALTER TABLE public.extracted_values ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.extracted_values FROM anon, authenticated, public;

COMMIT;
