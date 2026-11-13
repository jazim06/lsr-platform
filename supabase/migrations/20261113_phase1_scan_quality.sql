-- ==============================================================================
-- LSR Platform — Phase 1: scan quality per page
-- Migration: 20261113_phase1_scan_quality.sql
-- Task: P1-14 (flag blurred / faint scans and draft a request for a legible copy)
-- Apply BEFORE deploying the P1-14 backend. Additive only; existing rows stay NULL (not rated).
-- ==============================================================================

ALTER TABLE public.document_pages ADD COLUMN IF NOT EXISTS scan_quality VARCHAR(20);
ALTER TABLE public.document_pages DROP CONSTRAINT IF EXISTS document_pages_scan_quality_check;
ALTER TABLE public.document_pages
    ADD CONSTRAINT document_pages_scan_quality_check
    CHECK (scan_quality IS NULL OR scan_quality IN ('good', 'poor', 'blank'));
