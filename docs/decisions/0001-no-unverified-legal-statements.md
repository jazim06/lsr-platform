# ADR-0001: The software never states an unverified legal fact

- **Status:** Accepted
- **Date:** 2026-11-06
- **Related:** P0-01, P0-03, P0-04, P0-10; review findings R-06, R-07, R-08, R-09, R-10

## Context

The advocate signs the Legal Scrutiny Report and is professionally liable for it. The review found code that wrote legal conclusions nobody had reached: a report certifying a "Defective" title as "valid, marketable", a rule check calling a 5-year EC "30-year verified", default narratives such as "Continuous 30-year Form 15 search inspected", a fixed 0.96 confidence, and today's date standing in for a deed date. A bank officer reading such output cannot tell it apart from the advocate's own words.

## Decision

Every statement the system shows or prints must come from exactly one of these sources:

1. **Written by the advocate** (report narratives, notes, approved query text).
2. **Selected by the advocate**, where the system renders fixed wording for that choice (e.g. the conclusion paragraph for the chosen opinion outcome).
3. **Computed by code from document text**, phrased as what was read ("EC period read as 2020–2024"), with the source page cited. Never "verified".
4. **Proposed by AI**, always labelled as a draft or flag, linked to its source, and labelled with the engine that produced it.

Anything else stays visibly empty or unknown: `[Not yet written by the advocate]`, `Not detected`, `Opinion Pending`. Words such as *verified, certified, clear, marketable, digitally signed* may appear only when an advocate action or a real check stands behind them.

## Consequences

- Drafts look emptier at first. This is intended: the advocate sees what still needs their judgment.
- Report templates (Phase 1) must be content the advocate supplied or approved, stored per chamber.
- Reviewers apply the first item of the legal-safety checklist in [WORKFLOW.md](../WORKFLOW.md) to every change.

## Alternatives considered

- **Keep helpful defaults and rely on the advocate to edit them.** Rejected: defaults survive into signed reports exactly when the advocate is busiest, and the text looks authoritative.
- **Defaults with a "draft" watermark.** Rejected as the only safeguard: the watermark disappears once the report is signed, while the default text remains.
