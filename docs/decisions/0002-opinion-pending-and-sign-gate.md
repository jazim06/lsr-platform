# ADR-0002: Reports start as "Opinion Pending"; bank queries need explicit approval

- **Status:** Accepted
- **Date:** 2026-11-06
- **Related:** P0-02, P0-05; review findings R-08, R-11

## Context

New cases were created with the opinion preset to "Clear with Pre-Disbursement Conditions", and the report could be signed without the advocate ever choosing an opinion. Bank queries had their "approved" text filled with the AI draft at creation, and the copied letter to the bank included Draft and Waived queries. Both break the promise that nothing is final, or reaches the bank, without the advocate's decision.

## Decision

**Reports**
- New outcome value `Opinion Pending`; every new report starts with it, with empty narratives and no conditions.
- Signing is refused (HTTP 400) while the opinion is `Opinion Pending` or the chain-of-title narrative is empty.
- Opinion values are validated by the API (HTTP 422 for unknown values).

**Bank queries**
- A query is created as `Draft` with no approved text.
- Approving (`status = Approved`) snapshots the approved wording: the text sent with the request, otherwise the current draft.
- Editing the draft of an `Approved` query sends it back to `Draft` and clears the approved text. Queries already `Sent to Bank`, `Resolved` or `Waived` cannot be edited; raise a new query instead.
- `Sent to Bank` is allowed only from `Approved`.
- The bank letter (copied text and PDF) contains only `Approved` and `Sent to Bank` queries, using the approved wording.

## Consequences

- Requires a migration widening the `opinion_outcome` CHECK constraint and changing its default.
- Existing reports keep their current outcome; only new cases start as pending.
- The UI must show why the sign button is disabled and which queries are excluded from the letter.

## Alternatives considered

- **Warn instead of block when signing.** Rejected for the opinion itself: a signed report with no opinion is meaningless. A softer warning for unresolved critical findings is left to Phase 2, when findings become reliable.
- **Leave status free-form.** Rejected: the database already restricts values, so invalid input became a 500 error instead of a clear 422.
