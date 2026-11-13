import uuid
import re
import logging
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, File, Form, Response, Query, status
from starlette.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from app.db.session import get_db, SessionLocal
from app.db.models import CaseModel, DocumentModel, DocumentPageModel
from app.schemas.schemas import DocumentResponse, DocumentPageSnippet
from app.services.storage_service import storage_service, StorageUnavailableError
from app.services.pdf_service import pdf_service
from app.services import ocr_service
from app.core.security import get_current_user_stub, AuthenticatedUser

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Documents"])

MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB
# Status while scanned pages are read in the background (an existing allowed value in the DB schema).
READING_STATUS = "Extracting Text"
ALLOWED_MAGIC_SIGNATURES = [
    b"%PDF",              # PDF
    b"\xff\xd8\xff",      # JPEG
    b"\x89PNG\r\n\x1a\n", # PNG
    b"II*\x00",           # TIFF (little-endian)
    b"MM\x00*",           # TIFF (big-endian)
]


def validate_file_bytes(file_bytes: bytes, filename: str):
    """Enforces file size and magic-byte signature validation."""
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded document is empty.")

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Document exceeds maximum permitted size of 50 MB (received {len(file_bytes) / (1024 * 1024):.1f} MB)."
        )

    is_valid_type = any(file_bytes.startswith(sig) for sig in ALLOWED_MAGIC_SIGNATURES)
    if not is_valid_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported document format. Only PDF deeds and official property record images (JPEG, PNG, TIFF) are accepted."
        )


def get_authorized_case(case_id: str, user_id: str, db: Session) -> CaseModel:
    """Resolves a case by either UUID or case_number and verifies lawyer ownership."""
    case = db.query(CaseModel).filter(
        (CaseModel.id == case_id) | (CaseModel.case_number == case_id)
    ).first()
    if not case or case.lawyer_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return case


def hard_to_read_pages(pages) -> List[int]:
    """Scanned pages that are blurred/faint, or that showed ink but yielded no text (P1-14)."""
    return [p.page_number for p in pages
            if p.scan_quality == ocr_service.QUALITY_POOR
            or (p.ocr_engine == ocr_service.NOT_READ and p.scan_quality not in (None, ocr_service.QUALITY_BLANK))]


def serialize_document(d: DocumentModel, db: Session) -> DocumentResponse:
    pages = db.query(DocumentPageModel).filter(DocumentPageModel.document_id == d.id).order_by(DocumentPageModel.page_number.asc()).all()
    # Provide generous page text snippets for all pages so frontend has instant access to real OCR text
    snippets = [DocumentPageSnippet(page=p.page_number, text=p.raw_text[:2000]) for p in pages]

    file_url = f"/api/v1/documents/{d.id}/content"
    if d.processing_status == READING_STATUS:
        read_method = "pending"
    else:
        engines = {p.ocr_engine or "legacy" for p in pages}
        read_method = engines.pop() if len(engines) == 1 else ("none" if not engines else "mixed")

    return DocumentResponse(
        id=d.id,
        caseId=d.case_id,
        fileName=d.file_name,
        docType=d.doc_type,
        docDate=d.doc_date or "Not detected",
        registrationNumber=d.registration_number,
        subRegistrarOffice=d.sub_registrar_office,
        pageCount=d.page_count,
        fileSizeBytes=d.file_size_bytes,
        uploadedAt=d.uploaded_at.isoformat() if d.uploaded_at else datetime.now(timezone.utc).isoformat(),
        status=d.processing_status,
        confidenceScore=d.confidence_score,
        readMethod=read_method,
        hardToReadPages=hard_to_read_pages(pages),
        fileUrl=file_url,
        sampleSnippets=snippets,
    )


def _extract(file_bytes: bytes):
    """Runs extraction; returns (page_count, pages, metadata, failed)."""
    try:
        page_count, pages_data, metadata = pdf_service.extract_pages_and_metadata(file_bytes)
        return page_count, pages_data, metadata, False
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[Documents] Text extraction failed: {e}")
        return 0, [], {}, True


def _store_extraction(db: Session, doc: DocumentModel, extraction) -> None:
    """Writes pages and metadata, and sets status from what was actually read (ADR-0001)."""
    page_count, pages_data, metadata, failed = extraction
    readable = (not failed) and any(p.get("ocr_engine") != ocr_service.NOT_READ for p in pages_data)
    doc.page_count = page_count
    doc.doc_date = metadata.get("doc_date")  # stays empty when not detected; never today's date
    doc.registration_number = metadata.get("registration_number")
    doc.sub_registrar_office = metadata.get("sub_registrar_office")
    # Share of pages read from the PDF's own text layer (exact). OCR pages count as 0 because
    # per-page OCR accuracy is not measured (R-36, ADR-0004); readMethod says how pages were read.
    doc.confidence_score = round(
        sum(1 for p in pages_data if p.get("ocr_engine") == ocr_service.TEXT_LAYER) / len(pages_data), 3
    ) if pages_data else 0.0
    doc.processing_status = "Review Ready" if readable else "Failed"
    # Machine-read values for the advocate to confirm (P1-16, ADR-0004).
    from app.api.v1.values import store_values_for_document
    store_values_for_document(db, doc, pages_data)
    for page in pages_data:
        db.add(DocumentPageModel(
            document_id=doc.id,
            page_number=page["page_number"],
            raw_text=page["raw_text"],
            ocr_applied=page.get("ocr_applied", False),
            ocr_engine=page.get("ocr_engine", "legacy"),
            crosscheck_text=page.get("crosscheck_text"),
            scan_quality=page.get("scan_quality"),
            ocr_words=page.get("ocr_words"),
        ))


def read_document_in_background(doc_id: str, file_bytes: bytes) -> None:
    """Reads a scanned document after the upload response has been sent (P1-04)."""
    extraction = _extract(file_bytes)
    db = SessionLocal()
    try:
        doc = db.query(DocumentModel).filter(DocumentModel.id == doc_id).first()
        if not doc:
            logger.info(f"[Documents] {doc_id} was deleted while it was being read.")
            return
        _store_extraction(db, doc, extraction)
        db.commit()
        logger.info(f"[Documents] Finished reading {doc_id}: {doc.processing_status}.")
    except Exception as e:  # noqa: BLE001
        db.rollback()
        logger.error(f"[Documents] Could not save the reading of {doc_id}: {e}")
        doc = db.query(DocumentModel).filter(DocumentModel.id == doc_id).first()
        if doc:
            doc.processing_status = "Failed"
            db.commit()
    finally:
        db.close()


@router.post("/cases/{case_id}/documents/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    case_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    doc_type: str = Form("Sale Deed / Title Deed"),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)

    file_bytes = await file.read()
    validate_file_bytes(file_bytes, file.filename or "document.pdf")

    doc_id = f"doc-{uuid.uuid4().hex[:8]}"

    # Save to durable storage first; if that fails, nothing is recorded (ADR-0003).
    try:
        storage_path = storage_service.save_document_file(case.id, doc_id, file.filename or "document.pdf", file_bytes)
    except StorageUnavailableError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    new_doc = DocumentModel(
        id=doc_id,
        case_id=case.id,
        file_name=file.filename or "document.pdf",
        storage_path=storage_path,
        doc_type=doc_type,
        page_count=0,
        file_size_bytes=len(file_bytes),
        processing_status="Uploaded",
        confidence_score=0.0,
    )
    db.add(new_doc)
    if case.status == "Intake":
        case.status = "Document Processing"

    # Digital PDFs (every page has a text layer) are read now. Scans need OCR, which takes
    # seconds per page, so they are read after the response; the client polls the status.
    if await run_in_threadpool(pdf_service.needs_ocr, file_bytes):
        new_doc.processing_status = READING_STATUS
        db.commit()
        background_tasks.add_task(read_document_in_background, new_doc.id, file_bytes)
    else:
        db.flush()
        _store_extraction(db, new_doc, await run_in_threadpool(_extract, file_bytes))
        db.commit()

    db.refresh(new_doc)
    return serialize_document(new_doc, db)


def mark_interrupted_reads(older_than_minutes: int = 10) -> int:
    """
    At startup: documents left in READING_STATUS by a restart are marked Failed, so they are
    not shown as "being read" forever. Re-upload them. (A job queue replaces this in Phase 2.)
    """
    from datetime import timedelta
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=older_than_minutes)
    db = SessionLocal()
    try:
        stuck = [d for d in db.query(DocumentModel).filter(DocumentModel.processing_status == READING_STATUS).all()
                 if d.uploaded_at is None or (d.uploaded_at.replace(tzinfo=d.uploaded_at.tzinfo or timezone.utc) < cutoff)]
        for d in stuck:
            d.processing_status = "Failed"
        db.commit()
        return len(stuck)
    finally:
        db.close()


@router.get("/documents", response_model=List[DocumentResponse])
def list_all_advocate_documents(
    doc_type: Optional[str] = Query(None, alias="type"),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    """Lists all legal documents across all matters owned by the authenticated advocate."""
    query = (
        db.query(DocumentModel)
        .join(CaseModel, DocumentModel.case_id == CaseModel.id)
        .filter(CaseModel.lawyer_id == user.user_id)
    )
    if doc_type and doc_type != "All":
        query = query.filter(DocumentModel.doc_type == doc_type)

    docs = query.order_by(DocumentModel.uploaded_at.desc()).all()
    return [serialize_document(d, db) for d in docs]


@router.get("/cases/{case_id}/documents", response_model=List[DocumentResponse])
def list_case_documents(
    case_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    case = get_authorized_case(case_id, user.user_id, db)
    docs = db.query(DocumentModel).filter(DocumentModel.case_id == case.id).order_by(DocumentModel.uploaded_at.desc()).all()
    return [serialize_document(d, db) for d in docs]


@router.get("/documents/{doc_id}/content")
def get_document_content(
    doc_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    doc = db.query(DocumentModel).filter(DocumentModel.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    case = db.query(CaseModel).filter(CaseModel.id == doc.case_id).first()
    if not case or case.lawyer_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    content = storage_service.get_document_bytes(doc.storage_path)
    if not content:
        # Never serve a placeholder: a blank PDF would hide lost client documents (ADR-0003).
        logger.error(f"[Documents] File missing from storage for document {doc.id} ({doc.storage_path}).")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The document file is missing from storage. Re-upload it or contact support.",
        )

    media_type = "application/pdf"
    clean_name = doc.file_name.lower()
    if clean_name.endswith(".png"):
        media_type = "image/png"
    elif clean_name.endswith((".jpg", ".jpeg")):
        media_type = "image/jpeg"
    elif clean_name.endswith((".tif", ".tiff")):
        media_type = "image/tiff"

    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'inline; filename="{doc.file_name}"',
            "Cache-Control": "private, max-age=3600",
            "Accept-Ranges": "bytes",
        },
    )


@router.get("/documents/{doc_id}/pages")
def get_document_pages(
    doc_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    """Returns all extracted raw text and OCR status by page for the specified deed."""
    doc = db.query(DocumentModel).filter(DocumentModel.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    case = db.query(CaseModel).filter(CaseModel.id == doc.case_id).first()
    if not case or case.lawyer_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    pages = db.query(DocumentPageModel).filter(DocumentPageModel.document_id == doc.id).order_by(DocumentPageModel.page_number.asc()).all()
    return [
        {
            "pageNumber": p.page_number,
            "rawText": p.raw_text,
            "ocrApplied": p.ocr_applied,
            "ocrEngine": p.ocr_engine or "legacy",
            "crosscheckText": p.crosscheck_text,
            "scanQuality": p.scan_quality,
        }
        for p in pages
    ]


@router.get("/documents/{doc_id}/signed-url")
def get_document_signed_url(
    doc_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    doc = db.query(DocumentModel).filter(DocumentModel.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    # Strict tenancy check: caller must own the case to which the document belongs
    case = db.query(CaseModel).filter(CaseModel.id == doc.case_id).first()
    if not case or case.lawyer_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    signed_url = storage_service.get_signed_url(doc.storage_path, doc.id)
    return {"signed_url": signed_url}


@router.delete("/documents/{doc_id}", status_code=status.HTTP_200_OK)
def delete_document(
    doc_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user_stub),
):
    doc = db.query(DocumentModel).filter(DocumentModel.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    # Strict tenancy check: caller must own the case to which the document belongs
    case = db.query(CaseModel).filter(CaseModel.id == doc.case_id).first()
    if not case or case.lawyer_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    # Delete underlying file from storage
    storage_service.delete_document_file(doc.storage_path)

    db.delete(doc)
    db.commit()
    return {"success": True, "message": f"Document {doc_id} deleted"}
