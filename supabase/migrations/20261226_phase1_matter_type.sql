-- ==============================================================================
-- LSR Platform — Phase 1: matter type (bank, individual or corporate client)
-- Migration: 20261226_phase1_matter_type.sql
-- Task: P1-23
-- Apply BEFORE deploying the P1-23 backend. Additive only: every existing case becomes a bank matter.
-- ==============================================================================

ALTER TABLE public.cases ADD COLUMN IF NOT EXISTS matter_type VARCHAR(20) NOT NULL DEFAULT 'bank';
ALTER TABLE public.cases ADD COLUMN IF NOT EXISTS client_role VARCHAR(50);

ALTER TABLE public.cases DROP CONSTRAINT IF EXISTS cases_matter_type_check;
ALTER TABLE public.cases ADD CONSTRAINT cases_matter_type_check
    CHECK (matter_type IN ('bank', 'individual', 'corporate'));
