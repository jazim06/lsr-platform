-- ==============================================================================
-- LSR Platform — Phase 1: OCR word positions for highlighting values on scans
-- Migration: 20261113_phase1_ocr_words.sql
-- Task: P1-17
-- Apply BEFORE deploying the P1-17 backend. Additive only; existing rows stay NULL.
-- ==============================================================================

ALTER TABLE public.document_pages ADD COLUMN IF NOT EXISTS ocr_words JSONB;
