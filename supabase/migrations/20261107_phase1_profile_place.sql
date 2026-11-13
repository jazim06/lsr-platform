-- ==============================================================================
-- LSR Platform — Phase 1: chamber place on reports
-- Migration: 20261107_phase1_profile_place.sql
-- Task: P1-08 (the place printed under the advocate's signature)
-- Apply BEFORE deploying the P1-08 backend. Additive only.
-- ==============================================================================

ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS place VARCHAR(120);
