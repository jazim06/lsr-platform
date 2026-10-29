import type {
  CaseStatus,
  ChecklistCategory,
  ChecklistStatus,
  DocumentStatus,
  FindingDecision,
  QueryStatus,
  ReportStatus,
  Severity,
} from "@/lib/types";

/** Visual tone for status badges. Every tone is always paired with a text label. */
export type Tone = "neutral" | "info" | "brand" | "success" | "warning" | "critical" | "muted";

export const toneClasses: Record<Tone, string> = {
  neutral: "border-border bg-secondary text-secondary-foreground",
  info: "border-info/20 bg-info/10 text-info",
  brand: "border-brand/25 bg-brand/10 text-brand",
  success: "border-success/25 bg-success/10 text-success",
  warning: "border-warning/25 bg-warning/10 text-warning",
  critical: "border-destructive/25 bg-destructive/10 text-destructive",
  muted: "border-border bg-muted text-muted-foreground",
};

export const caseStatusMeta: Record<CaseStatus, { label: string; tone: Tone; step: number }> = {
  intake: { label: "Intake", tone: "neutral", step: 0 },
  document_processing: { label: "Processing documents", tone: "info", step: 1 },
  scrutiny_review: { label: "Scrutiny review", tone: "warning", step: 2 },
  queries_raised: { label: "Queries raised", tone: "brand", step: 3 },
  completed: { label: "Completed", tone: "success", step: 4 },
  archived: { label: "Archived", tone: "muted", step: 4 },
};

export const caseStages = ["Intake", "Documents", "Scrutiny", "Queries", "Report"];

export const documentStatusMeta: Record<DocumentStatus, { label: string; tone: Tone }> = {
  pending: { label: "Queued", tone: "neutral" },
  processing: { label: "Processing", tone: "info" },
  completed: { label: "Extracted", tone: "success" },
  failed: { label: "Failed", tone: "critical" },
};

export const severityMeta: Record<Severity, { label: string; tone: Tone }> = {
  critical: { label: "Critical", tone: "critical" },
  warning: { label: "Warning", tone: "warning" },
  info: { label: "Info", tone: "info" },
};

export const decisionMeta: Record<FindingDecision, { label: string; tone: Tone }> = {
  pending: { label: "Awaiting decision", tone: "neutral" },
  accepted: { label: "Accepted", tone: "success" },
  dismissed: { label: "Dismissed", tone: "muted" },
  modified: { label: "Modified", tone: "brand" },
  needs_review: { label: "Further review", tone: "warning" },
};

export const queryStatusMeta: Record<QueryStatus, { label: string; tone: Tone }> = {
  ai_suggested: { label: "AI suggested", tone: "info" },
  draft: { label: "Draft", tone: "neutral" },
  approved: { label: "Approved", tone: "brand" },
  sent: { label: "Recorded as sent", tone: "warning" },
  resolved: { label: "Resolved", tone: "success" },
  waived: { label: "Waived", tone: "muted" },
};

export const queryLifecycle: QueryStatus[] = ["ai_suggested", "draft", "approved", "sent", "resolved"];

export const reportStatusMeta: Record<ReportStatus, { label: string; tone: Tone }> = {
  draft: { label: "Draft", tone: "neutral" },
  in_review: { label: "In review", tone: "info" },
  finalized: { label: "Finalized", tone: "success" },
  superseded: { label: "Superseded", tone: "muted" },
};

export const checklistStatusMeta: Record<ChecklistStatus, { label: string; tone: Tone }> = {
  required: { label: "Missing", tone: "critical" },
  pending: { label: "Incomplete", tone: "warning" },
  received: { label: "Received", tone: "success" },
  not_applicable: { label: "Not applicable", tone: "muted" },
};

export const categoryLabels: Record<ChecklistCategory, string> = {
  title: "Title documents",
  sale_deeds: "Sale deeds & agreements",
  encumbrance: "Encumbrance certificates",
  revenue: "Revenue records",
  tax: "Tax receipts",
  approvals: "Approvals & sanctions",
  identity: "Identity documents",
  bank_specific: "Bank-specific requirements",
  other: "Other",
};
