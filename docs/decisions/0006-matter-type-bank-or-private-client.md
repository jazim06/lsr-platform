# ADR-0006: One pipeline for bank and private-client matters; the matter type changes only parties and wording

- **Status:** Accepted for the mechanism (P1-23). The client opinion wording is **proposed** until the advocate approves it.
- **Date:** 2026-12-26
- **Related:** P1-23, P1-24, P1-07; ADR-0001, ADR-0002

## Context

The advocate gets work from banks, but also directly from individuals (a buyer checking a property before purchase, an owner wanting a title opinion) and from companies. Until now every case had to name a bank, branch and loan, and every query, letter and report was addressed to a bank. The documents and the checks are the same in both kinds of work: a missing parent deed or an unreleased mortgage matters to a buyer as much as to a bank.

## Decision

1. A case has a **matter type**: `bank`, `individual` or `corporate`, chosen at intake and fixed afterwards (the report number is built from it). Cases created before P1-23 are bank matters.
2. Document reading, Check Values, code checks and AI scrutiny are **the same pipeline** for every matter type. What changes is who the parties are (bank and borrower, or client and role), who queries are addressed to, and the report and letter formats.
3. The bank prompt stays byte for byte as measured in P1-22. Client matters use the same prompt with the two bank-specific lines replaced.
4. Report outcomes keep their stored values for every matter type; client matters show and print them with client wording. The advocate still chooses the outcome; the software prints only the fixed wording for that choice (ADR-0001).

## Consequences

- One code path to test and evaluate. A check added for banks also runs for private clients.
- The client opinion wording (`_CLIENT_OPINION_CONCLUSIONS`) is legal text the advocate has not yet approved. It must be shown to him before the first real client report.
- The scrutiny evaluation has bank cases only; client-matter cases are to be added (P1-24).
- Checklists will differ per matter type, property type and document type (P1-24). They must be stored as data, not as separate code paths per matter type.

## Alternatives considered

- **A separate "quick check" flow for private clients** that skips intake. It would duplicate the pipeline and drift from it, and a private client's file deserves the same checks.
- **Keep the bank form and let the advocate type "N/A".** The report and letter would still be addressed to a bank manager, and "N/A" would print as if it were data.
- **A free-text client role.** Roles change the opinion wording (purchase or not), so they must be a fixed list.
