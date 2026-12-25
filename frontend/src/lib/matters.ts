// Matter types (P1-23), shown to users as "Case Type". Must match backend/app/core/matters.py.
// A bank matter is a borrower's file sent by a bank. Individual and corporate clients (a buyer
// checking a property before purchase, an owner, a developer) have no bank, branch or loan: their
// queries go to the client and their report is a title verification report.
import type { Case, LegalOpinionOutcome } from "@/types";

export type MatterType = "bank" | "individual" | "corporate";

export const MATTER_TYPES: { value: MatterType; label: string; hint: string }[] = [
  { value: "bank", label: "Bank / Financial Institution", hint: "Loan file from a bank or housing-finance company. Output: LSR." },
  { value: "individual", label: "Individual Client", hint: "A buyer, owner or seller who wants the title checked. Output: title verification report." },
  { value: "corporate", label: "Corporate Client", hint: "A company, developer or builder doing title due diligence. Output: title verification report." },
];

export const CLIENT_ROLES = ["Prospective Purchaser", "Owner / Vendor", "Developer / Builder", "Other"] as const;
export type ClientRole = (typeof CLIENT_ROLES)[number];

type MatterLike = Pick<Case, "bankName"> & { matterType?: MatterType | string | null };

export function isBankMatter(c: { matterType?: MatterType | string | null } | undefined | null): boolean {
  return !c?.matterType || c.matterType === "bank";
}

/** Who the matter is for: the bank's name, or "Individual client" / "Corporate client". */
export function partyLabel(c: MatterLike): string {
  if (isBankMatter(c)) return c.bankName;
  return c.matterType === "corporate" ? "Corporate client" : "Individual client";
}

/** "Borrower" for a bank matter, "Client" otherwise. */
export function personLabel(c: { matterType?: MatterType | string | null }): string {
  return isBankMatter(c) ? "Borrower" : "Client";
}

/** Who queries and the letter go to: "the bank" or "the client". */
export function recipient(c: { matterType?: MatterType | string | null }): string {
  return isBankMatter(c) ? "the bank" : "the client";
}

// The stored outcome values stay the same for every matter type; non-bank matters show them
// without the loan wording. Must match _CLIENT_OUTCOME_LABELS in backend/app/services/report_service.py.
const CLIENT_OUTCOME_LABELS: Partial<Record<LegalOpinionOutcome, string>> = {
  "Clear with Pre-Disbursement Conditions": "Clear Subject to Conditions",
  "Defective Title - Unfit for Mortgage": "Defective Title",
};

export function outcomeLabel(outcome: LegalOpinionOutcome, c: { matterType?: MatterType | string | null }): string {
  return isBankMatter(c) ? outcome : CLIENT_OUTCOME_LABELS[outcome] ?? outcome;
}

/** Query status "Sent to Bank" is stored as is; a client matter shows it as "Sent to Client". */
export function queryStatusLabel(status: string, c: { matterType?: MatterType | string | null }): string {
  return status === "Sent to Bank" && !isBankMatter(c) ? "Sent to Client" : status;
}
