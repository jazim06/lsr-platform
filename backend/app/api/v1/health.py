from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel
from app.core.config import settings
from app.services import ai_providers, ocr_service
from app.services.storage_service import storage_service

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    environment: str
    timestamp: str


class DetailedHealthResponse(HealthResponse):
    tenant_isolation_enforced: bool
    ai_service_configured: bool
    ai_provider: str = "gemini"
    ai_problem: Optional[str] = None  # why the AI cannot run (P1-21)
    storage_configured: bool
    storage_key_problem: Optional[str] = None
    ocr_tesseract_available: bool = False
    ocr_cloud_engine: Optional[str] = None


@router.get("/health", response_model=HealthResponse)
async def get_health() -> HealthResponse:
    """
    Basic liveness and health-check endpoint.
    Used by frontend, load balancers, and monitoring.
    """
    return HealthResponse(
        status="ok",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/health/details", response_model=DetailedHealthResponse)
async def get_detailed_health() -> DetailedHealthResponse:
    """
    Detailed readiness check showing component configuration states.
    """
    return DetailedHealthResponse(
        status="ok",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc).isoformat(),
        tenant_isolation_enforced=True,
        ai_service_configured=ai_providers.config_problem() is None,
        ai_provider=ai_providers.provider(),
        ai_problem=ai_providers.config_problem(),
        storage_configured=bool(settings.SUPABASE_URL and settings.SUPABASE_SERVICE_ROLE_KEY),
        storage_key_problem=storage_service.supabase_key_problem(),
        ocr_tesseract_available=ocr_service.tessdata_dir() is not None,
        ocr_cloud_engine=ocr_service.cloud_engine(),
    )
