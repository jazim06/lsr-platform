-- P1-21: the AI provider is a setting. Findings from an AI model other than Gemini
-- (AI_PROVIDER=openai_compatible: NVIDIA API catalog, Ollama, vLLM...) are labelled 'other_ai',
-- so a flag never claims to come from Gemini when it did not (P0-04).
ALTER TABLE public.scrutiny_findings DROP CONSTRAINT IF EXISTS scrutiny_findings_detection_source_check;
ALTER TABLE public.scrutiny_findings
    ADD CONSTRAINT scrutiny_findings_detection_source_check
    CHECK (detection_source IN ('gemini', 'other_ai', 'rule_engine', 'advocate', 'legacy'));
