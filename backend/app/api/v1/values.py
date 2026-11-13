"""Machine-read values the advocate confirms against the page (P1-16, ADR-0004)."""
from datetime import datetime, timezone
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.security import AuthenticatedUser, get_current_user_stub
from app.db.models import CaseModel, DocumentModel, DocumentPageModel, ExtractedValueModel
from app.db.session import get_db
from app.services.storage_service import storage_service
from app.services.value_extraction import KIND_LABELS, extract_from_pages, locate, locate_in_words

router = APIRouter(tags=["Values"])


class ValueResponse(BaseModel):
    id: str
    documentId: str
    documentName: str
    pageNumber: int
    kind: str
    kindLabel: str
    value: str
    context: Optional[str] = None
    engine: str
    crosscheck: str
    status: str
    correctedValue: Optional[str] = None
    reviewedAt: Optional[str] = None


class ValueReview(BaseModel):
    action: Literal["confirm", "correct", "reset"]
    correctedValue: Optional[str] = None


def _case(case_id: str, user_id: str, db: Session) -> CaseModel:
    case = db.query(CaseModel).filter((CaseModel.id == case_id) | (CaseModel.case_number == case_id)).first()
    if not case or case.lawyer_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return case


def _serialize(v: ExtractedValueModel, names: dict) -> ValueResponse:
    return ValueResponse(
        id=v.id, documentId=v.document_id, documentName=names.get(v.document_id, ""), pageNumber=v.page_number,
        kind=v.kind, kindLabel=KIND_LABELS.get(v.kind, v.kind), value=v.value, context=v.context, engine=v.engine,
        crosscheck=v.crosscheck, status=v.status, correctedValue=v.corrected_value,
        reviewedAt=v.reviewed_at.isoformat() if v.reviewed_at else None,
    )


def store_values_for_document(db: Session, doc: DocumentModel, pages: List[dict]) -> int:
    """
    Replaces the unreviewed values of a document with a fresh extraction. Values the advocate
    already confirmed or corrected are kept, and are not added twice.
    """
    db.query(ExtractedValueModel).filter(ExtractedValueModel.document_id == doc.id,
                                         ExtractedValueModel.status == "unconfirmed").delete()
    reviewed = {(v.kind, v.value) for v in db.query(ExtractedValueModel).filter(ExtractedValueModel.document_id == doc.id)}
    added = 0
    for item in extract_from_pages(pages):
        if (item["kind"], item["value"]) in reviewed:
            continue
        db.add(ExtractedValueModel(case_id=doc.case_id, document_id=doc.id, **item))
        added += 1
    return added


@router.get("/cases/{case_id}/values", response_model=List[ValueResponse])
def list_case_values(case_id: str, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(get_current_user_stub)):
    case = _case(case_id, user.user_id, db)
    names = {d.id: d.file_name for d in db.query(DocumentModel).filter(DocumentModel.case_id == case.id)}
    values = (db.query(ExtractedValueModel).filter(ExtractedValueModel.case_id == case.id)
              .order_by(ExtractedValueModel.document_id, ExtractedValueModel.page_number, ExtractedValueModel.kind).all())
    return [_serialize(v, names) for v in values]


@router.post("/cases/{case_id}/values/refresh", response_model=List[ValueResponse])
def refresh_case_values(case_id: str, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(get_current_user_stub)):
    """Re-reads values from the stored page text of every document (e.g. documents uploaded before P1-16)."""
    case = _case(case_id, user.user_id, db)
    for doc in db.query(DocumentModel).filter(DocumentModel.case_id == case.id):
        pages = db.query(DocumentPageModel).filter(DocumentPageModel.document_id == doc.id).all()
        store_values_for_document(db, doc, [{"page_number": p.page_number, "raw_text": p.raw_text,
                                             "ocr_engine": p.ocr_engine, "crosscheck_text": p.crosscheck_text} for p in pages])
    db.commit()
    return list_case_values(case.id, db, user)


@router.patch("/values/{value_id}", response_model=ValueResponse)
def review_value(value_id: str, payload: ValueReview, db: Session = Depends(get_db),
                 user: AuthenticatedUser = Depends(get_current_user_stub)):
    v = db.query(ExtractedValueModel).filter(ExtractedValueModel.id == value_id).first()
    if not v:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Value not found")
    _case(v.case_id, user.user_id, db)
    if payload.action == "correct":
        corrected = (payload.correctedValue or "").strip()
        if not corrected:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Type the correct value.")
        v.status, v.corrected_value, v.reviewed_at = "corrected", corrected, datetime.now(timezone.utc)
    elif payload.action == "confirm":
        v.status, v.corrected_value, v.reviewed_at = "confirmed", None, datetime.now(timezone.utc)
    else:
        v.status, v.corrected_value, v.reviewed_at = "unconfirmed", None, None
    db.commit()
    db.refresh(v)
    doc = db.query(DocumentModel).filter(DocumentModel.id == v.document_id).first()
    return _serialize(v, {v.document_id: doc.file_name if doc else ""})


@router.get("/documents/{doc_id}/pages/{page_number}/image")
def page_image(doc_id: str, page_number: int, highlight: Optional[str] = Query(None, max_length=255),
               db: Session = Depends(get_db), user: AuthenticatedUser = Depends(get_current_user_stub)):
    """The page as a PNG, with `highlight` marked when it can be located (pages with a text layer)."""
    import pymupdf

    doc = db.query(DocumentModel).filter(DocumentModel.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    _case(doc.case_id, user.user_id, db)
    content = storage_service.get_document_bytes(doc.storage_path)
    if not content:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="The document file is missing from storage.")
    try:
        pdf = pymupdf.open(stream=content, filetype="pdf")
        if not pdf.is_pdf:
            # JPEG / PNG / TIFF uploads open as image documents; drawing needs a PDF page (same size).
            pdf = pymupdf.open("pdf", pdf.convert_to_pdf())
        if not 1 <= page_number <= len(pdf):
            raise IndexError(page_number)
        page = pdf[page_number - 1]
    except Exception:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found")
    located = False
    if highlight:
        box = locate(page, highlight)
        if not box:
            # Scanned page: use Tesseract's word positions saved when it was read (P1-17).
            stored = db.query(DocumentPageModel).filter(DocumentPageModel.document_id == doc.id,
                                                        DocumentPageModel.page_number == page_number).first()
            box = locate_in_words(stored.ocr_words if stored else None, highlight)
        if box:
            page.draw_rect(pymupdf.Rect(*box) + (-3, -3, 3, 3), color=(0.95, 0.55, 0.0), width=2)
            located = True
    png = page.get_pixmap(dpi=110).tobytes("png")
    return Response(content=png, media_type="image/png",
                    headers={"Cache-Control": "private, no-store", "X-Value-Located": "yes" if located else "no"})
