export type CaseStatus =
  | "Intake"
  | "Document Processing"
  | "Scrutiny Review"
  | "Queries Raised"
  | "Completed";

export type PropertyType =
  | "Residential Plot"
  | "Apartment / Flat"
  | "Independent House / Villa"
  | "Commercial Property"
  | "Agricultural / Non-Agricultural Land";

export interface Case {
  id: string;
  caseNumber: string;
  /** P1-23: bank, individual or corporate (lib/matters.ts). Fixed at intake. */
  matterType: "bank" | "individual" | "corporate";
  /** Individual / corporate matters only: Prospective Purchaser, Owner / Vendor, Developer / Builder, Other. */
  clientRole?: string | null;
  /** The borrower (bank matter) or the client (individual / corporate matter). */
  borrowerName: string;
  coBorrowerName?: string;
  bankName: string;
  branch: string;
  propertyAddress: string;
  propertyType: PropertyType;
  surveyNumber: string;
  /** Patta number. The field keeps its old name (khata) to avoid a schema change. */
  khataNumber?: string;
  boundaries: {
    north: string;
    south: string;
    east: string;
    west: string;
  };
  loanAmount: string;
  loanType: string;
  status: CaseStatus;
  assignedLawyer: string;
  createdAt: string;
  updatedAt: string;
  documentCount: number;
  openQueriesCount: number;
  findingsCount: {
    critical: number;
    warning: number;
    info: number;
  };
}

// Tamil Nadu document types (P1-06). Must match backend/app/core/tn_documents.py; the list with
// Tamil names is in lib/document-types.ts. Older documents may carry earlier (Karnataka) type names.
export type DocumentType =
  | "Sale Deed / Title Deed"
  | "Mother Deed / Prior Deed"
  | "Settlement Deed"
  | "Partition Deed"
  | "Gift Deed"
  | "Release Deed"
  | "Will / Probate"
  | "Power of Attorney"
  | "Construction Agreement"
  | "Legal Heir Certificate"
  | "Death Certificate"
  | "Encumbrance Certificate (EC)"
  | "Patta / Chitta"
  | "A-Register Extract"
  | "Adangal"
  | "FMB Sketch"
  | "TSLR Extract"
  | "Property Tax Receipt"
  | "Layout Approval (DTCP / CMDA)"
  | "Building Plan Approval"
  | "Completion Certificate"
  | "Identity Proof (Aadhaar/PAN)"
  | "Other Ancillary Document";

export type DocumentProcessingStatus =
  | "Uploaded"
  | "Extracting Text"
  | "Classified"
  | "Review Ready"
  | "Failed";

export interface CaseDocument {
  id: string;
  caseId: string;
  fileName: string;
  docType: DocumentType;
  docDate: string;
  registrationNumber?: string;
  subRegistrarOffice?: string;
  pageCount: number;
  fileSizeBytes: number;
  uploadedAt: string;
  status: DocumentProcessingStatus;
  confidenceScore: number;
  /** How the server read the pages: text_layer, tesseract, gemini, rapidocr, mixed, none, legacy, pending (P1-04). */
  readMethod?: string;
  /** Scanned pages that are blurred, faint or unreadable (P1-14). */
  hardToReadPages?: number[];
  isSupplementary?: boolean;
  sampleSnippets?: Array<{ page: number; text: string }>;
  fileUrl?: string;
  isRealFile?: boolean;
  rawText?: string;
}

export type FindingSeverity = "critical" | "warning" | "info";

export type FindingCategory =
  | "Chain of Title Break"
  | "Missing Mandatory Document"
  | "Boundary Mismatch"
  | "Name Variation / Identity"
  | "Encumbrance / Charge"
  | "Tax / Revenue Default"
  | "Stamp Duty & Registration"
  | "Other Observation";

/** Which engine produced a finding (P0-04). Rule checks must never look like AI output.
 *  "other_ai": an AI model other than Gemini (AI_PROVIDER=openai_compatible, P1-21). */
export type DetectionSource = "gemini" | "other_ai" | "rule_engine" | "advocate" | "legacy";

export type LawyerDecision = "pending" | "accepted" | "dismissed" | "modified";

export interface ScrutinyFinding {
  id: string;
  caseId: string;
  title: string;
  category: FindingCategory;
  severity: FindingSeverity;
  description: string;
  sourceDocId: string;
  sourceDocName: string;
  pageNumber: number;
  evidenceSnippet: string;
  aiConfidence: number;
  lawyerDecision: LawyerDecision;
  lawyerNotes: string;
  modifiedFindingText?: string;
  suggestedQueryText?: string;
  reviewedAt?: string;
  isAiGenerated?: boolean;
  detectionSource?: DetectionSource;
  isRealDocEvidence?: boolean;
}

export type QueryStatus = "Draft" | "Approved" | "Sent to Bank" | "Resolved" | "Waived";

export interface CaseQuery {
  id: string;
  caseId: string;
  queryCode: string;
  title: string;
  draftText: string;
  lawyerApprovedText?: string;
  linkedFindingId?: string;
  linkedFindingTitle?: string;
  status: QueryStatus;
  createdAt: string;
  updatedAt: string;
  responseNotes?: string;
}

export type LegalOpinionOutcome =
  | "Opinion Pending"
  | "Clear and Marketable Title"
  | "Clear with Pre-Disbursement Conditions"
  | "Defective Title - Unfit for Mortgage"
  | "Awaiting Critical Query Resolution";

export interface LSRReportData {
  caseId: string;
  reportRefNumber: string;
  reportDate: string;
  opinionOutcome: LegalOpinionOutcome;
  /** Fixed wording for the selected outcome, from the API (single source with the PDF). */
  opinionConclusion?: string;
  advocateName: string;
  barEnrollmentNumber: string;
  chamberName?: string;
  chamberAddress: string;
  propertyDescription: string;
  boundariesSummary: string;
  chainOfTitleNarrative: string;
  encumbranceVerificationNotes: string;
  revenueRecordsNotes: string;
  preDisbursementConditions: string[];
  postDisbursementConditions: string[];
  generalObservations: string;
  isSigned: boolean;
  signedAt?: string;
}

export interface UserProfile {
  id: string;
  name: string;
  email: string;
  role: "Senior Empaneled Advocate" | "Associate Advocate" | "Legal Assistant";
  barEnrollmentNumber: string;
  chamberName: string;
  phone: string;
  address: string;
  /** Printed under the signature on reports and bank letters (P1-08). */
  place?: string;
}

export interface ScrutinyRuleTemplate {
  id: string;
  title: string;
  category: string;
  description: string;
  minChainYears: number;
  minEcYears: number;
  mandatoryDocuments: string[];
  stateJurisdiction: string;
  isActive: boolean;
}

/** A value read by machine from a document page; unconfirmed until the advocate checks it (P1-16, ADR-0004). */
export interface ExtractedValue {
  id: string;
  documentId: string;
  documentName: string;
  pageNumber: number;
  kind: "date" | "survey_number" | "document_number" | "patta_number" | "extent";
  kindLabel: string;
  value: string;
  context?: string | null;
  engine: string;
  crosscheck: "exact" | "agrees" | "disagrees" | "single_engine";
  status: "unconfirmed" | "confirmed" | "corrected";
  correctedValue?: string | null;
  reviewedAt?: string | null;
}
