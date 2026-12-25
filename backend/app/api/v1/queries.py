import uuid
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import CaseModel, CaseQueryModel, ScrutinyFindingModel
from app.schemas.schemas import QueryResponse, QueryCreate, QueryUpdate
from app.services.report_service import report_service
from app.core.matters import is_bank
from app.core.security import get_current_user_stub, AuthenticatedUser

router = APIRouter(tags=["Queries"])


def get_authorized_case(case_id: str, user_id: str, db: Session) -> CaseModel:
    """Resolves case by UUID or case_number and guarantees tenant isolation."""
    case = db.query(CaseModel).filter(
        (CaseModel.id == case_id) | (CaseModel.case_number == case_id)
    ).first()
    if not case or case.lawyer_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return case


def serialize_query(q: CaseQueryModel, db: Session) -> QueryResponse:
    finding_title = None
    if q.linked_finding_id:
        f = db.query(ScrutinyFindingModel).filter(ScrutinyFindingModel.id == q.linked_finding_id).first()
        if f:
            finding_title = f.title

    return QueryResponse(
        id=q.id,
        caseId=q.case_id,
        queryCode=q.query_code,
        title=q.title,
        draftText=q.draft_text,
        lawyerApprovedText=q.lawyer_approved_text,
        linkedFindingId=q.linked_finding_id,
        linkedFindingTitle=finding_title,
        status=q.status,
        createdAt=q.created_at.isoformat() if q.created_at else datetime.now(timezone.utc).isoformat(),
        updatedAt=q.updated_at.isoformat() if q.updated_at else datetime.now(timezone.utc).isoformat(),
        responseNotes=None,
    )


@router.get("/queries", response_model=List[QueryResponse])
def list_all_advocate_queries(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    """Lists all bank requisition queries across all matters owned by the authenticated advocate."""
    query = (
        db.query(CaseQueryModel)
        .join(CaseModel, CaseQueryModel.case_id == CaseModel.id)
        .filter(CaseModel.lawyer_id == user.user_id)
    )
    if status_filter and status_filter != "All":
        query = query.filter(CaseQueryModel.status == status_filter)

    queries = query.order_by(CaseQueryModel.created_at.desc()).all()
    return [serialize_query(q, db) for q in queries]


@router.get("/cases/{case_id}/queries", response_model=List[QueryResponse])
def list_case_queries(
    case_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)
    queries = db.query(CaseQueryModel).filter(CaseQueryModel.case_id == case.id).order_by(CaseQueryModel.created_at.desc()).all()
    return [serialize_query(q, db) for q in queries]


def next_query_code(db: Session, case_id: str) -> str:
    """REQ-<year>-NNN, one higher than any code the case has used, so a deleted query's code is never reused."""
    import re as _re
    year = datetime.now(timezone.utc).year
    used = [int(m.group(1)) for (code,) in db.query(CaseQueryModel.query_code).filter(CaseQueryModel.case_id == case_id)
            for m in [_re.search(r"-(\d+)$", code or "")] if m]
    return f"REQ-{year}-{(max(used) if used else 0) + 1:03d}"


def draft_query_from_finding(db: Session, case: CaseModel, finding) -> "CaseQueryModel | None":
    """
    When the advocate accepts a finding, its drafted bank query becomes a Draft query (P1-18).
    It still needs the advocate's approval before it can go to the bank (ADR-0002).
    """
    text = (finding.suggested_query_text or "").strip()
    if not text:
        return None
    existing = db.query(CaseQueryModel).filter(CaseQueryModel.linked_finding_id == finding.id).first()
    if existing:
        return existing
    q = CaseQueryModel(id=f"qry-{uuid.uuid4().hex[:8]}", case_id=case.id, linked_finding_id=finding.id,
                       query_code=next_query_code(db, case.id), title=finding.title[:255], draft_text=text,
                       lawyer_approved_text=None, status="Draft")
    db.add(q)
    if case.status in ["Intake", "Document Processing", "Scrutiny Review"]:
        case.status = "Queries Raised"
    return q


@router.post("/cases/{case_id}/queries", response_model=QueryResponse, status_code=status.HTTP_201_CREATED)
def create_case_query(
    case_id: str,
    payload: QueryCreate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)

    code = next_query_code(db, case.id)

    new_q = CaseQueryModel(
        id=f"qry-{uuid.uuid4().hex[:8]}",
        case_id=case.id,
        linked_finding_id=payload.linkedFindingId,
        query_code=code,
        title=payload.title.strip(),
        draft_text=payload.draftText.strip(),
        lawyer_approved_text=None,  # only an advocate approval sets this (ADR-0002)
        status="Draft",
    )
    db.add(new_q)

    # If case status was in earlier stages, advance to Queries Raised
    if case.status in ["Intake", "Document Processing", "Scrutiny Review"]:
        case.status = "Queries Raised"

    db.commit()
    db.refresh(new_q)
    return serialize_query(new_q, db)


@router.patch("/queries/{query_id}", response_model=QueryResponse)
def update_query(
    query_id: str,
    payload: QueryUpdate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    q = db.query(CaseQueryModel).filter(CaseQueryModel.id == query_id).first()
    if not q:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Query not found")

    case = db.query(CaseModel).filter(CaseModel.id == q.case_id).first()
    if not case or case.lawyer_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Query not found")

    apply_query_update(q, payload)

    db.commit()
    db.refresh(q)
    return serialize_query(q, db)


EDITABLE_STATUSES = {"Draft", "Approved"}


def apply_query_update(q: CaseQueryModel, payload: QueryUpdate) -> None:
    """
    Enforces the advocate approval gate (ADR-0002):
    - Wording can change only while Draft or Approved; changing it un-approves the query.
    - Approving snapshots the wording that will go to the bank.
    - 'Sent to Bank' requires an approved query.
    lawyerApprovedText sent without status=Approved is treated as an edit of the draft wording.
    """
    new_status = payload.status
    edited_text = payload.lawyerApprovedText if new_status != "Approved" else None
    if edited_text is None and payload.draftText is not None:
        edited_text = payload.draftText

    if edited_text is not None and edited_text.strip() != (q.draft_text or ""):
        if q.status not in EDITABLE_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"This query is already '{q.status}'. Raise a new query instead of editing it.",
            )
        q.draft_text = edited_text.strip()
        if q.status == "Approved":
            q.status = "Draft"
            q.lawyer_approved_text = None

    # No status change requested (re-sending "Approved" re-snapshots the wording, so it is not a no-op).
    if new_status is None or (new_status == q.status and new_status != "Approved"):
        return

    if new_status == "Approved":
        if q.status not in EDITABLE_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A query that is '{q.status}' cannot be approved again.",
            )
        wording = (payload.lawyerApprovedText or "").strip() or (q.draft_text or "").strip()
        if not wording:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot approve an empty query.")
        q.draft_text = wording
        q.lawyer_approved_text = wording
        q.status = "Approved"
    elif new_status == "Sent to Bank":
        if q.status != "Approved" or not q.lawyer_approved_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only an approved query can be marked as sent to the bank. Approve it first.",
            )
        q.status = "Sent to Bank"
    elif new_status == "Draft":
        if q.status not in EDITABLE_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A query that is '{q.status}' cannot return to Draft. Raise a new query instead.",
            )
        q.status = "Draft"
        q.lawyer_approved_text = None
    else:  # Resolved or Waived: closing a query needs no approval, nothing goes to the bank.
        q.status = new_status


LETTER_STATUSES = ("Approved", "Sent to Bank")


@router.get("/cases/{case_id}/queries/letter.pdf")
def download_query_letter(
    case_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    """Requisition letter to the bank containing only queries the advocate approved (ADR-0002)."""
    case = get_authorized_case(case_id, user.user_id, db)
    approved = (
        db.query(CaseQueryModel)
        .filter(CaseQueryModel.case_id == case.id, CaseQueryModel.status.in_(LETTER_STATUSES))
        .order_by(CaseQueryModel.created_at.asc())
        .all()
    )
    approved = [q for q in approved if (q.lawyer_approved_text or "").strip()]
    if not approved:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No approved queries yet. Approve at least one query before generating the bank letter.",
        )

    lawyer = case.lawyer
    prop = case.property
    letter_data = {
        "advocateName": lawyer.full_name if lawyer else "",
        "barEnrollmentNumber": lawyer.bar_enrollment_number if lawyer else "",
        "chamberName": lawyer.chamber_name if lawyer else "",
        "chamberAddress": lawyer.chamber_address if lawyer else "",
        "place": (lawyer.place or "") if lawyer else "",
    }
    case_data = {
        "matter_type": case.matter_type,
        "case_number": case.case_number,
        "borrower_name": case.borrower_name,
        "co_borrower_name": case.co_borrower_name,
        "bank_name": case.bank_name,
        "branch": case.branch,
        "property_address": prop.property_address if prop else "",
        "survey_number": prop.survey_number if prop else "",
    }
    queries_data = [
        {"query_code": q.query_code, "title": q.title, "approved_text": q.lawyer_approved_text}
        for q in approved
    ]
    pdf_bytes = report_service.generate_query_letter_pdf_bytes(letter_data, case_data, queries_data)
    clean_case_num = case.case_number.replace("/", "_").replace("\\", "_")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": (
            f'attachment; filename="{"Bank_Queries" if is_bank(case.matter_type) else "Requirements"}_{clean_case_num}.pdf"')},
    )


@router.delete("/queries/{query_id}", status_code=status.HTTP_200_OK)
def delete_query(
    query_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    q = db.query(CaseQueryModel).filter(CaseQueryModel.id == query_id).first()
    if not q:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Query not found")

    case = db.query(CaseModel).filter(CaseModel.id == q.case_id).first()
    if not case or case.lawyer_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Query not found")

    db.delete(q)
    db.commit()
    return {"success": True, "message": f"Query {query_id} deleted"}
