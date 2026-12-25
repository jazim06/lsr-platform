from typing import Optional, List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Response, Query, status
from sqlalchemy.orm import Session, joinedload
from app.db.session import get_db
from app.db.models import CaseModel, LSRReportModel, DocumentModel, ProfileModel
from app.schemas.schemas import ReportResponse, ReportUpdate
from app.services.report_service import report_service, opinion_conclusion, OPINION_PENDING
from app.core.security import get_current_user_stub, AuthenticatedUser

router = APIRouter(tags=["Reports"])


def get_authorized_case(case_id: str, user_id: str, db: Session) -> CaseModel:
    """Resolves case by UUID or case_number and guarantees tenant isolation."""
    case = db.query(CaseModel).filter(
        (CaseModel.id == case_id) | (CaseModel.case_number == case_id)
    ).first()
    if not case or case.lawyer_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return case


def serialize_report(r: LSRReportModel, case: CaseModel) -> ReportResponse:
    prop = case.property
    prop_desc = (
        f"{case.borrower_name} &bull; {prop.property_type if prop else 'Residential Plot'} &bull; "
        f"{prop.property_address if prop else ''} (Survey No. {prop.survey_number if prop else ''})"
    )
    boundaries = (
        f"North: {prop.boundary_north if prop else ''} | South: {prop.boundary_south if prop else ''} | "
        f"East: {prop.boundary_east if prop else ''} | West: {prop.boundary_west if prop else ''}"
    )

    lawyer = case.lawyer
    advocate_name = lawyer.full_name if lawyer else ""
    bar_enrollment = lawyer.bar_enrollment_number if lawyer else ""
    chamber_name = lawyer.chamber_name if lawyer else ""
    chamber_addr = lawyer.chamber_address if lawyer else ""

    # Unwritten sections stay empty: no invented narratives (ADR-0001).
    return ReportResponse(
        caseId=case.id,
        reportRefNumber=r.report_ref_number,
        reportDate=r.report_date,
        opinionOutcome=r.opinion_outcome,
        opinionConclusion=opinion_conclusion(
            r.opinion_outcome, case.bank_name, case.matter_type,
            client_name=" & ".join(n for n in (case.borrower_name, case.co_borrower_name) if n),
            client_role=case.client_role),
        advocateName=advocate_name,
        barEnrollmentNumber=bar_enrollment,
        chamberName=chamber_name,
        chamberAddress=chamber_addr,
        propertyDescription=prop_desc,
        boundariesSummary=boundaries,
        chainOfTitleNarrative=r.chain_of_title_narrative or "",
        encumbranceVerificationNotes=r.encumbrance_verification_notes or "",
        revenueRecordsNotes=r.revenue_records_notes or "",
        preDisbursementConditions=r.pre_disbursement_conditions or [],
        postDisbursementConditions=r.post_disbursement_conditions or [],
        generalObservations=r.general_observations or "",
        isSigned=r.is_signed,
        signedAt=r.signed_at.isoformat() if r.signed_at else None,
    )


@router.get("/reports", response_model=List[ReportResponse])
def list_all_advocate_reports(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    """Lists all draft and finalized LSR reports across all matters owned by the authenticated advocate."""
    query = (
        db.query(LSRReportModel)
        .join(CaseModel, LSRReportModel.case_id == CaseModel.id)
        .filter(CaseModel.lawyer_id == user.user_id)
        .options(joinedload(LSRReportModel.case))
    )
    if status_filter == "Signed":
        query = query.filter(LSRReportModel.is_signed == True)
    elif status_filter == "Draft":
        query = query.filter(LSRReportModel.is_signed == False)

    reports = query.order_by(LSRReportModel.updated_at.desc()).all()
    return [serialize_report(r, r.case) for r in reports if r.case is not None]


@router.get("/cases/{case_id}/report", response_model=ReportResponse)
def get_case_report(
    case_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)

    report = db.query(LSRReportModel).filter(LSRReportModel.case_id == case.id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report draft not found")

    return serialize_report(report, case)


@router.put("/cases/{case_id}/report", response_model=ReportResponse)
def update_case_report(
    case_id: str,
    payload: ReportUpdate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)

    report = db.query(LSRReportModel).filter(LSRReportModel.case_id == case.id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report draft not found")

    # Legal Immutability Check: Signed reports cannot be silently modified
    if report.is_signed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify a digitally signed and certified Legal Scrutiny Report. Use the amend endpoint to unlock for revision."
        )

    if payload.opinionOutcome:
        report.opinion_outcome = payload.opinionOutcome
    if payload.chainOfTitleNarrative is not None:
        report.chain_of_title_narrative = payload.chainOfTitleNarrative
    if payload.encumbranceVerificationNotes is not None:
        report.encumbrance_verification_notes = payload.encumbranceVerificationNotes
    if payload.revenueRecordsNotes is not None:
        report.revenue_records_notes = payload.revenueRecordsNotes
    if payload.preDisbursementConditions is not None:
        report.pre_disbursement_conditions = payload.preDisbursementConditions
    if payload.postDisbursementConditions is not None:
        report.post_disbursement_conditions = payload.postDisbursementConditions
    if payload.generalObservations is not None:
        report.general_observations = payload.generalObservations

    db.commit()
    db.refresh(report)
    return serialize_report(report, case)


@router.post("/cases/{case_id}/report/sign", response_model=ReportResponse)
def sign_case_report(
    case_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)

    report = db.query(LSRReportModel).filter(LSRReportModel.case_id == case.id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report draft not found")

    # Sign gate (ADR-0002): the advocate must have chosen an opinion and written the flow of title.
    if (report.opinion_outcome or OPINION_PENDING) == OPINION_PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Choose a legal opinion before approving the report.",
        )
    if not (report.chain_of_title_narrative or "").strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Write the flow-of-title narrative before approving the report.",
        )

    report.is_signed = True
    report.signed_at = datetime.now(timezone.utc)
    case.status = "Completed"

    db.commit()
    db.refresh(report)
    return serialize_report(report, case)


@router.post("/cases/{case_id}/report/amend", response_model=ReportResponse)
def amend_case_report(
    case_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    """Allows an empaneled advocate to unlock a previously signed report to make verified amendments."""
    case = get_authorized_case(case_id, user.user_id, db)

    report = db.query(LSRReportModel).filter(LSRReportModel.case_id == case.id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report draft not found")

    report.is_signed = False
    report.signed_at = None
    case.status = "Scrutiny Review"

    db.commit()
    db.refresh(report)
    return serialize_report(report, case)


@router.get("/cases/{case_id}/report/export-pdf")
def export_case_report_pdf(
    case_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)

    report = db.query(LSRReportModel).filter(LSRReportModel.case_id == case.id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report draft not found")

    prop = case.property
    case_dict = {
        "matter_type": case.matter_type,
        "client_role": case.client_role,
        "borrower_name": case.borrower_name,
        "co_borrower_name": case.co_borrower_name,
        "bank_name": case.bank_name,
        "branch": case.branch,
        "loan_amount": case.loan_amount,
        "property_address": prop.property_address if prop else "",
        "survey_number": prop.survey_number if prop else "",
        "khata_number": prop.khata_number if prop else "",
        "boundary_north": prop.boundary_north if prop else "",
        "boundary_south": prop.boundary_south if prop else "",
        "boundary_east": prop.boundary_east if prop else "",
        "boundary_west": prop.boundary_west if prop else "",
    }

    lawyer = case.lawyer
    report_dict = {
        "reportRefNumber": report.report_ref_number,
        "reportDate": report.report_date,
        "opinionOutcome": report.opinion_outcome,
        "advocateName": lawyer.full_name if lawyer else "",
        "barEnrollmentNumber": lawyer.bar_enrollment_number if lawyer else "",
        "chamberName": lawyer.chamber_name if lawyer else "",
        "chamberAddress": lawyer.chamber_address if lawyer else "",
        "place": (lawyer.place or "") if lawyer else "",
        "chainOfTitleNarrative": report.chain_of_title_narrative,
        "encumbranceVerificationNotes": report.encumbrance_verification_notes,
        "revenueRecordsNotes": report.revenue_records_notes,
        "preDisbursementConditions": report.pre_disbursement_conditions,
        "postDisbursementConditions": report.post_disbursement_conditions,
        "generalObservations": report.general_observations,
        "isSigned": report.is_signed,
        "signedAt": report.signed_at.isoformat() if report.signed_at else None,
    }

    docs = db.query(DocumentModel).filter(DocumentModel.case_id == case.id).all()
    docs_list = [
        {
            "file_name": d.file_name,
            "doc_type": d.doc_type,
            "doc_date": d.doc_date,
            "registration_number": d.registration_number,
        }
        for d in docs
    ]

    pdf_bytes = report_service.generate_lsr_pdf_bytes(report_dict, case_dict, docs_list)

    clean_case_num = case.case_number.replace("/", "_").replace("\\", "_")
    filename = f"LSR_Report_{clean_case_num}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
