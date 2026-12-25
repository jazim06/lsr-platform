import uuid
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import CaseModel, DocumentModel, DocumentPageModel, ScrutinyFindingModel, LSRReportModel
from app.schemas.schemas import FindingResponse, FindingCreate, FindingUpdate
from app.services.ai_scrutiny_service import ai_scrutiny_service
from app.core.security import get_current_user_stub, AuthenticatedUser
from app.api.v1.documents import READING_STATUS

router = APIRouter(tags=["Scrutiny"])


def get_authorized_case(case_id: str, user_id: str, db: Session) -> CaseModel:
    """Resolves case by UUID or case_number and guarantees tenant isolation."""
    case = db.query(CaseModel).filter(
        (CaseModel.id == case_id) | (CaseModel.case_number == case_id)
    ).first()
    if not case or case.lawyer_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return case


def serialize_finding(f: ScrutinyFindingModel) -> FindingResponse:
    return FindingResponse(
        id=f.id,
        caseId=f.case_id,
        title=f.title,
        category=f.category,
        severity=f.severity,
        description=f.description,
        sourceDocId=f.source_doc_id or "doc-general",
        sourceDocName=f.source_doc_name or "Not linked to a document",
        pageNumber=f.page_number,
        # Evidence is a quote from the document or nothing; never the description restated (ADR-0001).
        evidenceSnippet=f.evidence_snippet or "",
        aiConfidence=f.ai_confidence,
        lawyerDecision=f.lawyer_decision,
        lawyerNotes=f.lawyer_notes,
        suggestedQueryText=f.suggested_query_text,
        isAiGenerated=f.is_ai_generated,
        detectionSource=f.detection_source or "legacy",
        reviewedAt=f.reviewed_at.isoformat() if f.reviewed_at else None,
    )


@router.post("/cases/{case_id}/scrutiny/analyze", response_model=List[FindingResponse])
def run_ai_scrutiny(
    case_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)

    prop = case.property
    case_dict = {
        "matter_type": case.matter_type,
        "borrower_name": case.borrower_name,
        "co_borrower_name": case.co_borrower_name,
        "property_type": prop.property_type if prop else "Residential Plot",
        "survey_number": prop.survey_number if prop else "",
        "boundary_north": prop.boundary_north if prop else "",
        "boundary_south": prop.boundary_south if prop else "",
        "boundary_east": prop.boundary_east if prop else "",
        "boundary_west": prop.boundary_west if prop else "",
    }

    # Gather documents and pages
    documents = db.query(DocumentModel).filter(DocumentModel.case_id == case.id).all()
    # Scanned documents are read in the background (P1-04); scrutiny on half-read files would
    # report documents as missing or empty.
    still_reading = [d.file_name for d in documents if d.processing_status == READING_STATUS]
    if still_reading:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{len(still_reading)} document(s) are still being read ({', '.join(still_reading[:3])}). "
                   "Run scrutiny when reading has finished.",
        )
    docs_payload = []
    for d in documents:
        pages = db.query(DocumentPageModel).filter(DocumentPageModel.document_id == d.id).order_by(DocumentPageModel.page_number.asc()).all()
        docs_payload.append({
            "id": d.id,
            "file_name": d.file_name,
            "doc_type": d.doc_type,
            "doc_date": d.doc_date,
            "registration_number": d.registration_number,
            "page_count": d.page_count,
            "pages": [{"page_number": p.page_number, "raw_text": p.raw_text, "ocr_engine": p.ocr_engine,
                       "scan_quality": p.scan_quality} for p in pages],
        })

    # Execute AI Analysis
    generated_findings = ai_scrutiny_service.analyze_case_documents(case_dict, docs_payload)

    # Persist findings with intelligent refresh:
    # 1. Preserve manual advocate findings and findings that have already been reviewed/decided.
    # 2. Clear out unreviewed, automated AI findings ('pending') so re-runs never leak stale hallucinations.
    existing_findings = db.query(ScrutinyFindingModel).filter(ScrutinyFindingModel.case_id == case.id).all()
    preserved_map = {}
    for f in existing_findings:
        if not f.is_ai_generated or f.lawyer_decision != "pending":
            key = (f.category.lower().strip(), f.title.lower().strip())
            preserved_map[key] = f
        else:
            # Delete stale, unreviewed AI findings from previous runs
            db.delete(f)
    db.flush()

    saved_findings = []
    for gf in generated_findings:
        key = (gf["category"].lower().strip(), gf["title"].lower().strip())
        if key in preserved_map:
            # Lawyer has already acted on this finding or created a custom observation
            continue

        new_f = ScrutinyFindingModel(
            id=f"fnd-{uuid.uuid4().hex[:8]}",
            case_id=case.id,
            source_doc_id=gf.get("source_doc_id"),
            source_doc_name=gf.get("source_doc_name"),
            title=gf["title"],
            category=gf["category"],
            severity=gf["severity"],
            description=gf["description"],
            page_number=gf.get("page_number", 1),
            evidence_snippet=gf.get("evidence_snippet"),
            ai_confidence=gf.get("ai_confidence", 0.0),
            lawyer_decision=gf.get("lawyer_decision", "pending"),
            lawyer_notes=gf.get("lawyer_notes", ""),
            suggested_query_text=gf.get("suggested_query_text"),
            is_ai_generated=True,
            detection_source=gf.get("detection_source", "rule_engine"),
        )
        db.add(new_f)
        saved_findings.append(new_f)

    # Advance case status to Scrutiny Review if in earlier stages
    if case.status in ["Intake", "Document Processing"]:
        case.status = "Scrutiny Review"

    db.commit()

    # Return all findings for case
    all_findings = db.query(ScrutinyFindingModel).filter(ScrutinyFindingModel.case_id == case.id).order_by(ScrutinyFindingModel.created_at.desc()).all()
    return [serialize_finding(f) for f in all_findings]


@router.get("/scrutiny/findings", response_model=List[FindingResponse])
def list_all_advocate_findings(
    severity_filter: Optional[str] = Query(None, alias="severity"),
    decision_filter: Optional[str] = Query(None, alias="decision"),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    """Lists all scrutiny findings across all matters owned by the authenticated advocate."""
    query = (
        db.query(ScrutinyFindingModel)
        .join(CaseModel, ScrutinyFindingModel.case_id == CaseModel.id)
        .filter(CaseModel.lawyer_id == user.user_id)
    )
    if severity_filter and severity_filter != "All":
        query = query.filter(ScrutinyFindingModel.severity == severity_filter)
    if decision_filter and decision_filter != "All":
        query = query.filter(ScrutinyFindingModel.lawyer_decision == decision_filter)

    findings = query.order_by(ScrutinyFindingModel.created_at.desc()).all()
    return [serialize_finding(f) for f in findings]


@router.get("/cases/{case_id}/scrutiny/findings", response_model=List[FindingResponse])
def get_case_findings(
    case_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)
    findings = db.query(ScrutinyFindingModel).filter(ScrutinyFindingModel.case_id == case.id).order_by(ScrutinyFindingModel.created_at.desc()).all()
    return [serialize_finding(f) for f in findings]


@router.post("/cases/{case_id}/scrutiny/findings", response_model=FindingResponse, status_code=status.HTTP_201_CREATED)
def add_custom_finding(
    case_id: str,
    payload: FindingCreate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)

    # Link only to a document of this same case; anything else (empty, made-up or another
    # chamber's id) is stored unlinked instead of breaking the foreign key or crossing tenants.
    linked_doc = None
    if payload.sourceDocId:
        linked_doc = db.query(DocumentModel).filter(
            DocumentModel.id == payload.sourceDocId, DocumentModel.case_id == case.id
        ).first()

    new_f = ScrutinyFindingModel(
        id=f"fnd-{uuid.uuid4().hex[:8]}",
        case_id=case.id,
        source_doc_id=linked_doc.id if linked_doc else None,
        source_doc_name=linked_doc.file_name if linked_doc else "Not linked to a document",
        title=payload.title.strip(),
        category=payload.category,
        severity=payload.severity,
        description=payload.description.strip(),
        page_number=payload.pageNumber,
        evidence_snippet=payload.evidenceSnippet or "",
        ai_confidence=payload.aiConfidence,
        lawyer_decision=payload.lawyerDecision,
        lawyer_notes=payload.lawyerNotes or "",
        suggested_query_text=payload.suggestedQueryText,
        is_ai_generated=False,
        detection_source="advocate",
        reviewed_at=datetime.now(timezone.utc),
    )
    db.add(new_f)
    db.commit()
    db.refresh(new_f)
    return serialize_finding(new_f)


@router.patch("/scrutiny/findings/{finding_id}", response_model=FindingResponse)
def update_finding(
    finding_id: str,
    payload: FindingUpdate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    f = db.query(ScrutinyFindingModel).filter(ScrutinyFindingModel.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")

    case = db.query(CaseModel).filter(CaseModel.id == f.case_id).first()
    if not case or case.lawyer_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")

    if payload.decision:
        f.lawyer_decision = payload.decision
        f.reviewed_at = datetime.now(timezone.utc)

        # If decision is accepted, auto-sync with draft LSR report if report exists
        if payload.decision == "accepted":
            report = db.query(LSRReportModel).filter(LSRReportModel.case_id == f.case_id).first()
            if report and not report.is_signed:
                conditions = list(report.pre_disbursement_conditions or [])
                condition_text = f"Advocate Condition: Resolution of {f.title} as per Bank Requisition."
                if condition_text not in conditions:
                    conditions.append(condition_text)
                    report.pre_disbursement_conditions = conditions
            # The finding's drafted bank query becomes a Draft query for the advocate to approve (P1-18).
            from app.api.v1.queries import draft_query_from_finding
            draft_query_from_finding(db, case, f)

    if payload.notes is not None:
        f.lawyer_notes = payload.notes.strip()
    if payload.title:
        f.title = payload.title.strip()
    if payload.severity:
        f.severity = payload.severity

    db.commit()
    db.refresh(f)
    return serialize_finding(f)
