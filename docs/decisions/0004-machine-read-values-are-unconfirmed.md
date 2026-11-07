# ADR-0004: Machine-read values stay unconfirmed until the advocate confirms them

- **Status:** Proposed. To be accepted with the OCR engine decision (P1-03), after the advocate's real cases (P1-10) and the data-handling decision (P1-09).
- **Date:** 2026-11-07
- **Related:** P1-03, P1-04; review findings R-36, R-39; extends [ADR-0001](0001-no-unverified-legal-statements.md)

## Context

The OCR evaluation on public Tamil Nadu samples (2026-11-07) produced three results:

- **RapidOCR** (current production path) reads 0% of Tamil terms, and still reports 0.66–0.98 confidence (R-36).
- **Tesseract** `tam+eng` reads 65% of Tamil terms. It garbles or drops what it cannot read, but it does not invent text.
- **Gemini 3.5 Flash** (vision) reads 97% of Tamil terms. But where the image is blurred or half-visible, it sometimes writes a plausible value instead of `[unclear]`. On 5 samples it:
  - invented an extent ("180 சென்ட்" where the figure is blurred);
  - guessed a survey subdivision ("2/8", where the image reads "2/3") and a year;
  - changed a visible village name (R-39).

These are exactly the values title scrutiny depends on: survey numbers, extents, dates, document numbers, names. A wrong value that looks right is worse than a missing one, because the advocate has no reason to look twice. Scans from banks are often faint, stamped or photocopied many times.

## Decision

1. Every value the system extracts from a document is stored with its source page, its position on the page where the engine gives one, the engine that produced it, and a status:
   - **unconfirmed**, the default;
   - **confirmed**, after the advocate has checked it against the page image;
   - **corrected**, after the advocate has changed it.
2. Numbers, dates, survey/subdivision numbers, document numbers, extents and names are cross-checked by a second, independent engine. When the engines disagree, or one of them could not read the text, the value is flagged **"check against the page"**.
3. The UI shows each unconfirmed value next to its crop of the page image. Confirming takes one click, and correcting means typing over it.
4. Findings and report text may use unconfirmed values only when labelled as such (for example "extent read as 1.80 acres, not yet confirmed"). The report cannot be approved for issue while a value it relies on is unconfirmed.
5. Engine confidence scores are shown only where they have been measured to mean something for that script and document type. RapidOCR's score on Tamil is never shown.

## Consequences

- The advocate gets speed, from machine reading, without silent errors, because the cross-check and image crop point at what needs a human eye.
- More engineering: positions or crops per value, a second engine, confirmation state in the database and the UI. This belongs with the extraction pipeline in Phase 2. P1-04 starts it by recording the engine and dropping the meaningless confidence.
- Evaluation must measure invention, not only recall: values written where the answer key marks the text as unreadable. This is added to `backend/eval` with P1-03.

## Alternatives considered

- **Trust the best engine.** Rejected: the best engine on recall is the one that invents values.
- **Tesseract only.** Safer, but it misses about a third of the Tamil terms on clean printouts. It suits the cross-check role, not the main reader role.
- **Ask the model to say "unclear".** Already in the prompt. The model still invented values, so a prompt is not a control.
