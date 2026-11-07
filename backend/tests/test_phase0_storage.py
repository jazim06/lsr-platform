"""P0-08: fail closed on storage and database (ADR-0003)."""
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.db.models import DocumentModel
from app.db.session import SessionLocal, assert_database_allowed_for_environment
from app.services.storage_service import storage_service, StorageUnavailableError, LOCAL_STORAGE_DIR
from tests.phase0_helpers import make_text_pdf, new_case

client = TestClient(app)


def _supabase_configured():
    return (patch.object(settings, "SUPABASE_URL", "https://example.supabase.co"),
            patch.object(settings, "SUPABASE_SERVICE_ROLE_KEY", "service-key"))


def _local_file(case_id: str, doc_id: str, name: str):
    return LOCAL_STORAGE_DIR / "cases" / case_id / f"{doc_id}_{name}"


@pytest.mark.parametrize("failure", ["network", "rejected"])
def test_supabase_failure_raises_and_writes_nothing_locally(failure):
    fake_client = MagicMock()
    if failure == "network":
        fake_client.post.side_effect = OSError("connection refused")
    else:
        fake_client.post.return_value = MagicMock(status_code=500)
    url_patch, key_patch = _supabase_configured()
    with url_patch, key_patch, patch("httpx.Client") as client_cls:
        client_cls.return_value.__enter__.return_value = fake_client
        with pytest.raises(StorageUnavailableError):
            storage_service.save_document_file("case-x", f"doc-{failure}", "deed.pdf", b"%PDF-1.4 test")
    assert not _local_file("case-x", f"doc-{failure}", "deed.pdf").exists()


def test_upload_returns_503_and_records_no_document_when_storage_fails():
    case_id = new_case(client)
    with patch.object(storage_service, "save_document_file", side_effect=StorageUnavailableError("storage down")):
        res = client.post(f"/api/v1/cases/{case_id}/documents/upload",
                          files={"file": ("deed.pdf", make_text_pdf("Sale deed text"), "application/pdf")})
    assert res.status_code == 503
    db = SessionLocal()
    try:
        assert db.query(DocumentModel).filter(DocumentModel.case_id == case_id).count() == 0
    finally:
        db.close()


def test_production_without_supabase_storage_refuses():
    with patch.object(settings, "APP_ENV", "production"), patch.object(settings, "SUPABASE_URL", ""):
        with pytest.raises(StorageUnavailableError):
            storage_service.save_document_file("case-prod", "doc-prod", "deed.pdf", b"%PDF-1.4 test")
    assert not _local_file("case-prod", "doc-prod", "deed.pdf").exists()


def test_development_without_supabase_saves_locally():
    with patch.object(settings, "APP_ENV", "development"), patch.object(settings, "SUPABASE_URL", ""):
        path = storage_service.save_document_file("case-dev", "doc-dev", "deed.pdf", b"%PDF-1.4 test")
    assert (LOCAL_STORAGE_DIR / path).exists()
    storage_service.delete_document_file(path)


def test_missing_file_returns_404_not_a_placeholder_pdf():
    case_id = new_case(client)
    up = client.post(f"/api/v1/cases/{case_id}/documents/upload",
                     files={"file": ("deed.pdf", make_text_pdf("Sale deed text for storage test"), "application/pdf")})
    assert up.status_code == 201
    doc_id = up.json()["id"]
    db = SessionLocal()
    try:
        storage_path = db.query(DocumentModel).filter(DocumentModel.id == doc_id).first().storage_path
    finally:
        db.close()
    storage_service.delete_document_file(storage_path)

    res = client.get(f"/api/v1/documents/{doc_id}/content")
    assert res.status_code == 404


def test_production_refuses_sqlite():
    with pytest.raises(RuntimeError):
        assert_database_allowed_for_environment("sqlite", "production")
    assert_database_allowed_for_environment("postgresql", "production")
    assert_database_allowed_for_environment("sqlite", "development")
