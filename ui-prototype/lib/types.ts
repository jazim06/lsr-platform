/**
 * Prototype entity interfaces. These mirror the shape the UI needs and are
 * intended to be mapped onto real FastAPI / Supabase responses during integration.
 */

export type Role = "firm_admin" | "advocate" | "legal_assistant";

export interface TeamMember {
  id: string;
  name: string;
  email: string;
  role: Role;
  title: string;
  enrollmentNo?: string;
  phone?: string;
  status: "active" | "invited" | "suspended";
  lastActive?: string;
}

export type CaseStatus =
  | "intake"
  | "document_processing"
  | "scrutiny_review"
  | "queries_raised"
  | "completed"
  | "archived";

export type CaseType =
  | "Home Loan — Purchase"
  | "Loan Against Property"
  | "Construction Loan"
  | "Balance Transfer"
  | "Plot Purchase Loan";

export type PropertyType =
  | "Residential Flat"
  | "Independent House"
  | "Residential Plot"
  | "Commercial Unit"
  | "Agricultural Land (Converted)";

export interface Case {
  id: string;
  ref: string;
  bankRef?: string;
  borrower: string;
  coBorrower?: string;
  bank: string;
  branch: string;
  caseType: CaseType;
  propertyType: PropertyType;
  propertyAddress: string;
  surveyNo: string;
  khataNo?: string;
  extent: string;
  district: string;
  state: string;
  boundaries: { north: string; south: string; east: string; west: string };
  loanAmount: number;
  status: CaseStatus;
  assignedTo: string;
  createdAt: string;
  updatedAt: string;
  dueDate: string;
  nextAction: string;
  notes?: string;
  checklistCategories: ChecklistCategory[];
}

export type ChecklistCategory =
  | "title"
  | "sale_deeds"
  | "encumbrance"
  | "revenue"
  | "tax"
  | "approvals"
  | "identity"
  | "bank_specific"
  | "other";

export type DocumentStatus = "pending" | "processing" | "completed" | "failed";

export interface DocumentPage {
  page: number;
  heading?: string;
  lines: string[];
}

export interface CaseDocument {
  id: string;
  caseId: string;
  fileName: string;
  docType: string;
  category: ChecklistCategory;
  uploadedAt: string;
  uploadedBy: string;
  sizeBytes: number;
  pageCount: number;
  status: DocumentStatus;
  failureReason?: string;
  executedOn?: string;
  registrationNo?: string;
  pages?: DocumentPage[];
  history: { at: string; event: string; detail?: string }[];
}

export type Severity = "critical" | "warning" | "info";

/** Where a finding originated. Kept distinct so advocates can tell AI output from deterministic checks. */
export type FindingOrigin = "ai_suggestion" | "rule_check";

export type FindingDecision =
  | "pending"
  | "accepted"
  | "dismissed"
  | "modified"
  | "needs_review";

export interface FindingReviewEntry {
  at: string;
  by: string;
  decision: FindingDecision | "note";
  note?: string;
}

export interface Finding {
  id: string;
  caseId: string;
  title: string;
  description: string;
  severity: Severity;
  origin: FindingOrigin;
  documentId?: string;
  page?: number;
  /** Verbatim excerpt extracted from the source document. Absent when no evidence was located. */
  evidence?: string;
  expected?: string;
  explanation?: string;
  /** Only present when the scrutiny service actually returned a confidence value. */
  confidence?: number;
  missingDocument?: string;
  decision: FindingDecision;
  advocateConclusion?: string;
  reviewLog: FindingReviewEntry[];
  createdAt: string;
}

export type ChecklistStatus = "required" | "received" | "pending" | "not_applicable";

export interface ChecklistItem {
  id: string;
  caseId: string;
  category: ChecklistCategory;
  label: string;
  status: ChecklistStatus;
  documentId?: string;
  reviewState: "not_started" | "in_review" | "reviewed";
  missingInfo?: string;
  note?: string;
}

export type QueryStatus =
  | "ai_suggested"
  | "draft"
  | "approved"
  | "sent"
  | "resolved"
  | "waived";

export type QueryRecipient = "Bank" | "Borrower / Client" | "Builder / Developer" | "Sub-Registrar";

export interface Query {
  id: string;
  ref: string;
  caseId: string;
  title: string;
  body: string;
  recipient: QueryRecipient;
  priority: "high" | "medium" | "low";
  status: QueryStatus;
  editedByAdvocate: boolean;
  relatedFindingId?: string;
  relatedChecklistId?: string;
  createdAt: string;
  updatedAt: string;
  approvedBy?: string;
  sentRecordedAt?: string;
  resolutionNote?: string;
}

export type ReportStatus = "draft" | "in_review" | "finalized" | "superseded";

export interface ReportContent {
  documentsExamined: { no: number; title: string; date: string; regNo?: string; nature: string }[];
  chronology: { period: string; holder: string; instrument: string }[];
  particulars: { label: string; value: string }[];
  findings: { severity: Severity; text: string }[];
  missingDocuments: string[];
  queries: string[];
  observations: string;
  conclusion: string;
  limitations: string[];
}

export interface Report {
  id: string;
  ref: string;
  caseId: string;
  type: "Legal Scrutiny Report" | "Supplementary Opinion";
  version: number;
  status: ReportStatus;
  updatedAt: string;
  preparedBy: string;
  finalizedAt?: string;
  finalizedBy?: string;
  parentReportId?: string;
  amendmentReason?: string;
  content: ReportContent;
  audit: { at: string; by: string; event: string }[];
}

export type ActivityKind = "case" | "document" | "finding" | "query" | "report";

export interface ActivityEvent {
  id: string;
  caseId?: string;
  kind: ActivityKind;
  actor: string;
  event: string;
  reference?: string;
  at: string;
  /** true for events created during this browser session (not persisted anywhere). */
  sessionOnly?: boolean;
}

export interface AppNotification {
  id: string;
  title: string;
  body: string;
  at: string;
  read: boolean;
  href: string;
}
