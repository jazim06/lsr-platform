from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, model_validator
from datetime import datetime

from app.core.matters import BANK, CLIENT_ROLES, MATTER_TYPES

MatterType = Literal["bank", "individual", "corporate"]
ClientRole = Literal["Prospective Purchaser", "Owner / Vendor", "Developer / Builder", "Other"]
assert set(MatterType.__args__) == set(MATTER_TYPES) and set(ClientRole.__args__) == set(CLIENT_ROLES)


# ------------------------------------------------------------------------------
# Case Schemas
# ------------------------------------------------------------------------------
class BoundariesSchema(BaseModel):
    north: str = ""
    south: str = ""
    east: str = ""
    west: str = ""


class CaseCreate(BaseModel):
    # P1-23: bank matters need the bank; individual and corporate clients need their role instead.
    matterType: MatterType = BANK
    clientRole: Optional[ClientRole] = None
    # The borrower (bank matter) or the client (individual / corporate matter).
    borrowerName: str
    coBorrowerName: Optional[str] = None
    bankName: str = ""
    branch: str = ""
    loanAmount: str = ""
    loanType: str = "Housing Loan / Mortgage Scrutiny"
    propertyType: str = "Residential Plot"
    propertyAddress: str
    # Optional for non-bank matters: the advocate may read it from the documents (Check Values).
    surveyNumber: str = ""
    khataNumber: Optional[str] = None
    boundaries: BoundariesSchema = Field(default_factory=BoundariesSchema)
    caseNumber: Optional[str] = None

    @model_validator(mode="after")
    def _parties_for_matter_type(self):
        if not self.borrowerName.strip():
            raise ValueError("Enter the borrower's or client's name.")
        if not self.propertyAddress.strip():
            raise ValueError("Enter the property address.")
        if self.matterType == BANK:
            if not self.bankName.strip():
                raise ValueError("A bank case needs the bank's name.")
            self.clientRole = None
        else:
            if not self.clientRole:
                raise ValueError("Choose the client's role (purchaser, owner, developer or other).")
            # A non-bank matter has no bank or loan: nothing bank-related is stored for it.
            self.bankName = self.branch = self.loanAmount = self.loanType = ""
        return self


class CaseUpdate(BaseModel):
    status: Optional[str] = None
    clientRole: Optional[ClientRole] = None
    borrowerName: Optional[str] = None
    coBorrowerName: Optional[str] = None
    bankName: Optional[str] = None
    branch: Optional[str] = None
    loanAmount: Optional[str] = None
    loanType: Optional[str] = None
    propertyAddress: Optional[str] = None
    propertyType: Optional[str] = None
    surveyNumber: Optional[str] = None
    khataNumber: Optional[str] = None
    boundaries: Optional[BoundariesSchema] = None


class CaseSummary(BaseModel):
    id: str
    caseNumber: str
    matterType: MatterType = BANK
    clientRole: Optional[str] = None
    borrowerName: str
    coBorrowerName: Optional[str] = None
    bankName: str
    branch: str
    propertyAddress: str
    propertyType: str
    surveyNumber: str
    khataNumber: Optional[str] = None
    boundaries: BoundariesSchema
    loanAmount: str
    loanType: str
    status: str
    assignedLawyer: str = "Empaneled Advocate"
    createdAt: str
    updatedAt: str
    documentCount: int = 0
    openQueriesCount: int = 0
    findingsCount: Dict[str, int] = Field(default_factory=lambda: {"critical": 0, "warning": 0, "info": 0})


# ------------------------------------------------------------------------------
# Profile Schemas
# ------------------------------------------------------------------------------
class ProfileResponse(BaseModel):
    id: str
    fullName: str
    email: Optional[str] = None
    barEnrollmentNumber: Optional[str] = None
    chamberName: Optional[str] = None
    chamberAddress: Optional[str] = None
    place: Optional[str] = None
    phone: Optional[str] = None
    role: str = "Senior Empaneled Advocate"
    createdAt: Optional[str] = None
    updatedAt: Optional[str] = None


class ProfileUpdate(BaseModel):
    fullName: Optional[str] = None
    barEnrollmentNumber: Optional[str] = None
    chamberName: Optional[str] = None
    chamberAddress: Optional[str] = None
    place: Optional[str] = None
    phone: Optional[str] = None


# ------------------------------------------------------------------------------
# Document Schemas
# ------------------------------------------------------------------------------
class DocumentPageSnippet(BaseModel):
    page: int
    text: str


class DocumentResponse(BaseModel):
    id: str
    caseId: str
    fileName: str
    docType: str
    docDate: str
    registrationNumber: Optional[str] = None
    subRegistrarOffice: Optional[str] = None
    pageCount: int
    fileSizeBytes: int
    uploadedAt: str
    status: str
    confidenceScore: float = 1.0
    # How the pages were read: text_layer, tesseract, gemini, rapidocr, none, mixed, legacy,
    # or pending while reading runs (P1-04). Shown instead of an OCR confidence (ADR-0004).
    readMethod: str = "legacy"
    # Scanned pages that are blurred, faint or unreadable (P1-14).
    hardToReadPages: List[int] = Field(default_factory=list)
    fileUrl: Optional[str] = None
    sampleSnippets: List[DocumentPageSnippet] = Field(default_factory=list)


# ------------------------------------------------------------------------------
# Scrutiny Finding Schemas
# ------------------------------------------------------------------------------
FindingCategory = Literal[
    "Chain of Title Break",
    "Missing Mandatory Document",
    "Boundary Mismatch",
    "Name Variation / Identity",
    "Encumbrance / Charge",
    "Tax / Revenue Default",
    "Stamp Duty & Registration",
    "Other Observation",
]

# Where a finding came from (P0-04): shown to the advocate so rule checks never pose as AI.
DetectionSource = Literal["gemini", "rule_engine", "advocate", "legacy"]

FindingSeverity = Literal["critical", "warning", "info"]
LawyerDecision = Literal["pending", "accepted", "dismissed", "modified"]


class FindingCreate(BaseModel):
    title: str
    category: str
    severity: str
    description: str
    sourceDocId: Optional[str] = None
    sourceDocName: Optional[str] = None
    pageNumber: int = 1
    evidenceSnippet: Optional[str] = None
    aiConfidence: float = 0.0  # not shown; never an invented value (ADR-0001)
    suggestedQueryText: Optional[str] = None
    lawyerDecision: str = "accepted"
    lawyerNotes: Optional[str] = "Manually recorded by Empaneled Advocate."


class FindingUpdate(BaseModel):
    decision: Optional[str] = None
    notes: Optional[str] = None
    title: Optional[str] = None
    severity: Optional[str] = None


class FindingResponse(BaseModel):
    id: str
    caseId: str
    title: str
    category: str
    severity: str
    description: str
    sourceDocId: str
    sourceDocName: str
    pageNumber: int
    evidenceSnippet: str
    aiConfidence: float
    lawyerDecision: str
    lawyerNotes: str
    suggestedQueryText: Optional[str] = None
    isAiGenerated: bool = True
    detectionSource: str = "legacy"
    reviewedAt: Optional[str] = None


# ------------------------------------------------------------------------------
# Case Query (Bank Requisition) Schemas
# ------------------------------------------------------------------------------
class QueryCreate(BaseModel):
    title: str
    draftText: str
    linkedFindingId: Optional[str] = None
    linkedFindingTitle: Optional[str] = None


QueryStatus = Literal["Draft", "Approved", "Sent to Bank", "Resolved", "Waived"]


class QueryUpdate(BaseModel):
    status: Optional[QueryStatus] = None
    lawyerApprovedText: Optional[str] = None
    draftText: Optional[str] = None
    responseNotes: Optional[str] = None


class QueryResponse(BaseModel):
    id: str
    caseId: str
    queryCode: str
    title: str
    draftText: str
    lawyerApprovedText: Optional[str] = None
    linkedFindingId: Optional[str] = None
    linkedFindingTitle: Optional[str] = None
    status: str
    createdAt: str
    updatedAt: str
    responseNotes: Optional[str] = None


# ------------------------------------------------------------------------------
# LSR Report Schemas
# ------------------------------------------------------------------------------
OpinionOutcome = Literal[
    "Opinion Pending",
    "Clear and Marketable Title",
    "Clear with Pre-Disbursement Conditions",
    "Defective Title - Unfit for Mortgage",
    "Awaiting Critical Query Resolution",
]


class ReportUpdate(BaseModel):
    opinionOutcome: Optional[OpinionOutcome] = None
    chainOfTitleNarrative: Optional[str] = None
    encumbranceVerificationNotes: Optional[str] = None
    revenueRecordsNotes: Optional[str] = None
    preDisbursementConditions: Optional[List[str]] = None
    postDisbursementConditions: Optional[List[str]] = None
    generalObservations: Optional[str] = None


class ReportResponse(BaseModel):
    caseId: str
    reportRefNumber: str
    reportDate: str
    opinionOutcome: str
    # Fixed wording for the outcome the advocate selected (ADR-0001, source 2). Single source for UI and PDF.
    opinionConclusion: str = ""
    advocateName: str = ""
    barEnrollmentNumber: Optional[str] = None
    chamberName: Optional[str] = None
    chamberAddress: Optional[str] = None
    propertyDescription: str
    boundariesSummary: str
    chainOfTitleNarrative: str
    encumbranceVerificationNotes: str
    revenueRecordsNotes: str
    preDisbursementConditions: List[str]
    postDisbursementConditions: List[str]
    generalObservations: str
    isSigned: bool
    signedAt: Optional[str] = None


# ------------------------------------------------------------------------------
# Composite Full Case Details (High-Performance Single-Roundtrip Hydration)
# ------------------------------------------------------------------------------
class CaseFullDetailsResponse(BaseModel):
    case: CaseSummary
    documents: List[DocumentResponse] = Field(default_factory=list)
    findings: List[FindingResponse] = Field(default_factory=list)
    queries: List[QueryResponse] = Field(default_factory=list)
    report: Optional[ReportResponse] = None
