-- ==============================================================================
-- LSR Platform — Phase 1 OCR provenance
-- Migration: 20261107_phase1_ocr_provenance.sql
-- Task: P1-04 (record how each page was read; keep the cross-check reading)
-- Decision: docs/decisions/0004-machine-read-values-are-unconfirmed.md
--
-- Apply BEFORE deploying the P1-04 backend. Additive only; existing rows become 'legacy'.
-- ==============================================================================

BEGIN;

ALTER TABLE public.document_pages
    ADD COLUMN IF NOT EXISTS ocr_engine VARCHAR(30) NOT NULL DEFAULT 'legacy';
ALTER TABLE public.document_pages DROP CONSTRAINT IF EXISTS document_pages_ocr_engine_check;
ALTER TABLE public.document_pages
    ADD CONSTRAINT document_pages_ocr_engine_check
    CHECK (ocr_engine IN ('text_layer', 'tesseract', 'gemini', 'rapidocr', 'none', 'legacy'));

-- Tesseract's reading of a page whose raw_text came from a cloud engine (cross-check, ADR-0004).
ALTER TABLE public.document_pages ADD COLUMN IF NOT EXISTS crosscheck_text TEXT;

COMMIT;
