import os
import re
import shutil
import logging
from pathlib import Path
from typing import Tuple, Optional
from app.core.config import settings

logger = logging.getLogger(__name__)

# Base storage directory
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
LOCAL_STORAGE_DIR = (BACKEND_DIR / "storage").resolve()
LOCAL_STORAGE_DIR.mkdir(parents=True, exist_ok=True)


def sanitize_filename(name: str) -> str:
    """Strips path elements and restricts characters to prevent path traversal."""
    clean_name = Path(name).name
    # Keep only alphanumeric, hyphens, underscores, dots
    clean_name = re.sub(r"[^A-Za-z0-9_.-]", "_", clean_name)
    return clean_name or "document.pdf"


class StorageUnavailableError(RuntimeError):
    """Raised when a document cannot be stored durably. Callers must fail the request (ADR-0003)."""


class StorageService:
    def __init__(self):
        self.bucket_name = "legal-documents"

    # Read settings at call time so configuration (and tests) cannot drift from what was cached at import.
    @property
    def supabase_url(self) -> Optional[str]:
        return settings.SUPABASE_URL.strip().rstrip("/") if settings.SUPABASE_URL else None

    @property
    def supabase_key(self) -> Optional[str]:
        return settings.SUPABASE_SERVICE_ROLE_KEY.strip() if settings.SUPABASE_SERVICE_ROLE_KEY else None

    def supabase_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_key and "placeholder" not in self.supabase_key)

    def supabase_key_problem(self) -> Optional[str]:
        """
        Explains a SUPABASE_SERVICE_ROLE_KEY that cannot work, or returns None. The anon key sits
        next to the service_role key in the Supabase dashboard and is easily pasted by mistake (R-44).
        New-format secret keys (sb_secret_...) are not JWTs and are not checked here.
        """
        key = self.supabase_key or ""
        if not key or "placeholder" in key or key.count(".") != 2:
            return None
        try:
            import base64
            import json
            part = key.split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        except Exception:
            return None
        role = claims.get("role")
        if role != "service_role":
            return (f"SUPABASE_SERVICE_ROLE_KEY holds a '{role}' key, not the service_role key. "
                    "Copy the service_role secret from Supabase > Project Settings > API Keys.")
        ref = claims.get("ref")
        if ref and self.supabase_url and ref not in self.supabase_url:
            return f"SUPABASE_SERVICE_ROLE_KEY belongs to project '{ref}', not to SUPABASE_URL."
        return None

    def save_document_file(self, case_id: str, doc_id: str, file_name: str, file_bytes: bytes) -> str:
        """
        Saves document bytes durably and returns the relative storage_path.
        Sanitizes filenames to prevent path traversal.

        Fail-closed rules (ADR-0003):
        - Supabase configured: the upload succeeds there, or StorageUnavailableError is raised.
          Nothing is written to local disk as a silent substitute.
        - Supabase not configured: local disk in development only; production raises.
        """
        clean_file_name = sanitize_filename(file_name)
        clean_case_id = re.sub(r"[^A-Za-z0-9_-]", "_", case_id)
        clean_doc_id = re.sub(r"[^A-Za-z0-9_-]", "_", doc_id)
        relative_path = f"cases/{clean_case_id}/{clean_doc_id}_{clean_file_name}"

        if self.supabase_configured():
            import httpx
            headers = {
                "Authorization": f"Bearer {self.supabase_key}",
                "apikey": self.supabase_key,
            }
            upload_url = f"{self.supabase_url}/storage/v1/object/{self.bucket_name}/{relative_path}"
            try:
                with httpx.Client(timeout=30.0) as client:
                    resp = client.post(upload_url, headers=headers, content=file_bytes)
            except Exception as e:
                logger.error(f"[StorageService] Supabase upload error for {relative_path}: {e}")
                raise StorageUnavailableError("Document storage is unreachable. The document was not saved.") from e
            if resp.status_code in (200, 201):
                logger.info(f"[StorageService] Uploaded to Supabase: {relative_path}")
                return relative_path
            logger.error(f"[StorageService] Supabase rejected upload for {relative_path}: HTTP {resp.status_code}")
            problem = self.supabase_key_problem()
            raise StorageUnavailableError(
                f"Document storage rejected the upload (HTTP {resp.status_code}). The document was not saved."
                + (f" Server configuration: {problem}" if problem else "")
            )

        if settings.is_production:
            raise StorageUnavailableError("Document storage is not configured on the server. The document was not saved.")

        logger.warning("[StorageService] Supabase storage not configured; saving to local disk (development only).")
        dest_dir = (LOCAL_STORAGE_DIR / "cases" / clean_case_id).resolve()
        if not dest_dir.is_relative_to(LOCAL_STORAGE_DIR):
            raise ValueError("Invalid storage directory path")
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = (dest_dir / f"{clean_doc_id}_{clean_file_name}").resolve()
        if not dest_path.is_relative_to(LOCAL_STORAGE_DIR):
            raise ValueError("Invalid destination file path")

        with open(dest_path, "wb") as f:
            f.write(file_bytes)

        return relative_path

    def get_document_bytes(self, storage_path: str) -> Optional[bytes]:
        """Reads document bytes from storage with strict boundary enforcement."""
        try:
            local_path = (LOCAL_STORAGE_DIR / storage_path).resolve()
            if local_path.is_relative_to(LOCAL_STORAGE_DIR) and local_path.exists() and local_path.is_file():
                with open(local_path, "rb") as f:
                    return f.read()
        except Exception as e:
            logger.warning(f"[StorageService] Local read failed or invalid path '{storage_path}': {e}")

        # If stored in Supabase Storage
        if self.supabase_configured():
            try:
                import httpx
                download_url = f"{self.supabase_url}/storage/v1/object/authenticated/{self.bucket_name}/{storage_path}"
                headers = {
                    "Authorization": f"Bearer {self.supabase_key}",
                    "apikey": self.supabase_key,
                }
                with httpx.Client(timeout=10.0) as client:
                    resp = client.get(download_url, headers=headers)
                    if resp.status_code == 200:
                        return resp.content
            except Exception as e:
                logger.warning(f"[StorageService] Supabase read failed: {e}")

        return None

    def delete_document_file(self, storage_path: str) -> bool:
        """Deletes document file from local storage and Supabase storage."""
        deleted = False
        try:
            local_path = (LOCAL_STORAGE_DIR / storage_path).resolve()
            if local_path.is_relative_to(LOCAL_STORAGE_DIR) and local_path.exists():
                local_path.unlink()
                deleted = True
        except Exception as e:
            logger.warning(f"[StorageService] Local delete failed for '{storage_path}': {e}")

        if self.supabase_configured():
            try:
                import httpx
                headers = {
                    "Authorization": f"Bearer {self.supabase_key}",
                    "apikey": self.supabase_key,
                }
                delete_url = f"{self.supabase_url}/storage/v1/object/{self.bucket_name}/{storage_path}"
                with httpx.Client(timeout=5.0) as client:
                    resp = client.delete(delete_url, headers=headers)
                    if resp.status_code in [200, 204]:
                        deleted = True
            except Exception as e:
                logger.warning(f"[StorageService] Supabase delete failed: {e}")

        return deleted

    def get_signed_url(self, storage_path: str, doc_id: str) -> str:
        """Returns accessible URL for viewing the document."""
        return f"/api/v1/documents/{doc_id}/content"


storage_service = StorageService()
