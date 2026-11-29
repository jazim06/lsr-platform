import time
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1.router import api_v1_router
from app.api.v1.health import get_health, HealthResponse
from app.db.init_db import init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: initialize database tables and seed if necessary
    logger.info(f"[{settings.APP_NAME}] Initializing database tables...")
    try:
        init_db()
        logger.info(f"[{settings.APP_NAME}] Database initialized successfully.")
        from app.api.v1.documents import mark_interrupted_reads
        interrupted = mark_interrupted_reads()
        if interrupted:
            logger.warning(f"[{settings.APP_NAME}] {interrupted} document(s) were left half-read by a restart and are marked Failed.")
    except Exception as e:
        logger.error(f"[{settings.APP_NAME}] Database initialization error: {e}")
        # Fail closed in production: a backend without its database must not accept traffic (ADR-0003).
        if settings.is_production:
            raise

    from app.services.storage_service import storage_service
    key_problem = storage_service.supabase_key_problem()
    if key_problem:
        logger.error(f"[{settings.APP_NAME}] Storage: {key_problem} Uploads will fail until this is fixed.")
        if settings.is_production:
            raise RuntimeError(key_problem)  # fail closed (ADR-0003)

    from app.services import ai_providers
    ai_blocker = ai_providers.production_blocker()
    if ai_blocker:
        logger.error(f"[{settings.APP_NAME}] AI: {ai_blocker}.")
        raise RuntimeError(ai_blocker)  # fail closed (ADR-0003)
    ai_problem = ai_providers.config_problem()
    if ai_problem:
        logger.warning(f"[{settings.APP_NAME}] AI: off ({ai_problem}); scrutiny runs the code checks only.")
    else:
        logger.info(f"[{settings.APP_NAME}] AI: {ai_providers.describe()}.")
        trial = ai_providers.trial_service() if ai_providers.provider() == "openai_compatible" else None
        if trial:
            logger.warning(f"[{settings.APP_NAME}] AI: {trial} is for testing only. Use fictional or public "
                           "test documents, never client files.")

    from app.services import ocr_service
    ocr = ocr_service.ocr_status()
    if ocr["tesseract"]:
        logger.info(f"[{settings.APP_NAME}] OCR: Tesseract ({settings.OCR_TESSERACT_LANGS}); cloud OCR: {ocr['cloud'] or 'off'}.")
    else:
        logger.error(f"[{settings.APP_NAME}] OCR: Tesseract language files (tam, eng) are missing, so scanned pages "
                     "fall back to English-only OCR. Run: python -m app.tools.fetch_tessdata")
    logger.info(f"[{settings.APP_NAME}] Starting up in {settings.APP_ENV} mode...")
    yield
    # Shutdown: clean up connections
    logger.info(f"[{settings.APP_NAME}] Shutting down gracefully...")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Backend API for Property Document Verification and Legal Scrutiny Reports (LSR).",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS Middleware for Next.js frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers_and_timing(request: Request, call_next):
    """Production security headers and request performance tracking."""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = f"{process_time:.4f}s"
    response.headers["X-Content-Type-Options"] = "nosniff"

    # Frame embedding configuration: allow authenticated advocate portal to embed deeds in iframe
    origins_str = " ".join(settings.CORS_ORIGINS) if settings.CORS_ORIGINS else "'self'"
    response.headers["Content-Security-Policy"] = f"frame-ancestors 'self' {origins_str}"

    if request.url.path.endswith("/content") or "/documents/" in request.url.path:
        # Document preview endpoints: rely on frame-ancestors to permit frontend iframe embedding
        if "X-Frame-Options" in response.headers:
            del response.headers["X-Frame-Options"]
    else:
        response.headers["X-Frame-Options"] = "SAMEORIGIN"

    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


# Root-level health check endpoint for load balancers and simple pings
app.get("/health", response_model=HealthResponse, tags=["Health"])(get_health)

# API v1 Router (/api/v1/...)
app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["Root"])
async def root():
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "docs": "/docs",
        "health": "/health",
    }
