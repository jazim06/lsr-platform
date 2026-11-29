# ADR-0005: The AI provider is a setting, chosen by measurement and the advocate's data decision

- **Status:** Accepted for the mechanism (P1-21). The provider for client documents is decided with P1-09.
- **Date:** 2026-11-29
- **Related:** P1-09, P1-20, P1-21, P1-22; ADR-0001, ADR-0003

## Context

Until now scrutiny could only call the Gemini API. Three options are open, and each trades cost, quality and where client documents go:

- **Gemini API** (an API key). Simple, about ₹50–200 per file at 2027 list prices. Region not chosen. The free tier lets Google use the content to improve its products, so client documents need a key with billing on.
- **Vertex AI**: the same Gemini models under Google Cloud's business terms, in a chosen region (Mumbai, `asia-south1`, if the model is offered there).
- **Open models** (Nemotron, Gemma, Qwen...): run on our own GPU server or on a machine in the advocate's office, so no AI company sees the documents. NVIDIA's free API serves them for testing, but its trial terms forbid production use and confidential or personal data.

No one has published how these models do on Tamil Nadu title documents. A choice made now would be a guess.

## Decision

1. `AI_PROVIDER` selects `gemini`, `vertex` or `openai_compatible`. The last one covers any OpenAI-style chat API: NVIDIA's API catalog, Ollama, vLLM, llama.cpp. The call policy (retries, model fallback, total time budget) and the grounding of findings are the same for every provider.
2. A finding records what produced it. `detection_source` is `gemini` for Gemini (either route) and `other_ai` for any other model. A flag never claims to come from Gemini when it did not.
3. Fail closed. Production refuses to start with an unknown provider, invalid provider settings, or a trial-only endpoint (NVIDIA's free API). A provider that is simply not set up yet does not stop the backend: scrutiny then shows "rule checks only".
4. The provider for client documents is chosen with two inputs. The first is the scrutiny evaluation on fictional cases (P1-22), adding real anonymised cases when P1-10 provides them. The second is the advocate's data-handling decision (P1-09).

## Consequences

- Switching providers is a configuration change. The code checks run on every scrutiny whichever provider is set, and their findings are the same.
- The evaluation has to be re-run when the prompt, a provider or a model changes. `python -m eval.scrutiny_eval` does it in minutes.
- The Postgres check constraint on `scrutiny_findings.detection_source` gains `other_ai` (migration `20261129_phase1_ai_provider.sql`).
- Settings named `GEMINI_TIMEOUT_SECONDS`, `GEMINI_TOTAL_BUDGET_SECONDS` and `GEMINI_RETRIES` apply to every provider. They keep their names so existing `.env` files keep working.
- The exact model that answered is in the backend log and in the evaluation report, not yet in the database or the API. It is to be stored per finding with the audit log (Phase 3).
- Cloud OCR (`OCR_CLOUD_ENGINE`) is separate and still Gemini-only. Open OCR models are compared in step 3 of the plan, on the OCR evaluation.

## Alternatives considered

- **Choose Gemini and stop.** It is cheapest to build. But it locks in a decision that P1-09 may overturn, and leaves us no way to measure the alternatives.
- **One SDK per provider** (google-genai, openai, NVIDIA's own). Each adds a dependency, and the same OpenAI-style HTTP call serves every open-model server.
- **Fine-tune an open model now.** There is no labelled data to train on yet (P1-10). The evaluation comes first.
