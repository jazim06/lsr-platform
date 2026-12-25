# Product Context

## The client and the job

Our first customer is a **bank-empanelled advocate in Tamil Nadu (Chennai)**. Banks and housing-finance companies send the advocate a borrower's property file before approving a loan. The advocate:

1. checks that the property documents are genuine, complete and consistent;
2. when something is missing or doubtful, raises a **query** to the bank (never to the borrower directly); the bank collects the document from the borrower and sends it back;
3. issues a **Legal Scrutiny Report (LSR)**, a title opinion that the bank relies on to create a mortgage.

The advocate is legally responsible for every LSR. The software assists; it never decides.

The advocate also takes work directly from **individuals and companies** (for example a buyer who wants a property checked before purchase). The same checks apply; queries go to the client, and the output is a title verification report instead of an LSR (P1-23, ADR-0006).

```
Bank ──file──▶ Advocate ──queries──▶ Bank ──asks──▶ Borrower
  ▲                                    │
  └────────────── LSR ◀── more docs ───┘
```

## Modules

### Module A — Document scrutiny (in progress)

1. **Intake.** Case with borrower, bank, branch, loan type, property type.
2. **Read and classify.** OCR every page (Tamil and English), identify each document type.
3. **Extract.** Parties, survey number and subdivision, extent, boundaries, document number and date, SRO, stamp duty, encumbrances.
4. **Cross-check.** Unbroken chain of title; survey number, extent and boundaries consistent across deed, patta, EC and FMB; names; EC covers the required period; red flags.
5. **Checklist.** Compare the documents present with the bank's required list for that property type.
6. **Draft queries** in the advocate's wording.
7. **Advocate review** of every flag next to its source page. Nothing goes out without the advocate's approval.
8. **Track and close.** Query status, documents received, re-check, LSR in each bank's format.

### Module B — Field-staff tracking (not started, Phase 4)

Staff physically carry original documents between bank, SRO and chamber. Trip-based tracking tied to a case: live GPS only during a trip, geofenced check-in with photo and receiver OTP, alerts for deviation or delay, and a custody log of who holds which originals. Requires written staff consent (DPDP Act).

## Users

| Role | Can do |
|---|---|
| Advocate (empanelled) | Everything; the only role that approves queries and signs reports |
| Associate / junior advocate | Review, draft findings and queries; cannot sign |
| Clerk | Intake, uploads, tracking |
| Field staff | Mobile app trips (Module B) |
| Bank officer | External; receives query letters and reports (no login yet) |
| Private client (individual or company) | External; a buyer, owner, seller or developer who instructs the advocate directly. Receives the requirements letter and the title verification report (no login yet). See ADR-0006 |

Today the code isolates data per advocate only; chamber roles arrive in Phase 3.

## Tamil Nadu domain terms

| Term | Meaning |
|---|---|
| Sale / settlement / partition / gift / release deed | Registered conveyances that make up the chain of title |
| Parent (link / mother) documents | Earlier deeds showing how the seller got title |
| EC (Encumbrance Certificate) | Sub-Registrar's record of registered transactions on a property for a period. Form 15 lists transactions; Form 16 is a nil EC. Available online via TNREGINET |
| Patta | Revenue record of the holder of the land, issued by the revenue department |
| Chitta | Village revenue record of ownership, extent and land classification |
| Adangal | Village account showing land use and cultivation details |
| FMB sketch | Field Measurement Book sketch: dimensions and boundaries of the survey field |
| SRO | Sub-Registrar Office where a deed was registered |
| DTCP / CMDA approval | Layout or building approval (DTCP outside the Chennai metro area, CMDA inside it) |
| Poramboke | Government land that cannot be privately sold; a serious red flag |
| Guideline value | Government minimum value used for stamp duty |
| Legal heir certificate | Needed when title passed by inheritance |
| MODT | Memorandum of Deposit of Title Deeds; creates the equitable mortgage |

Each bank's required-documents checklist and its query and LSR formats are still **to be collected from the advocate** (Phase 1).

## Principles

- The advocate is responsible; the software drafts. Every AI statement links to its source page.
- Built with one advocate as design partner, designed for many: multi-tenant SaaS later, IP stays with us.
- Client documents are confidential: India-region storage, encryption, an audit trail, and no cross-customer use of documents.
