from typing import List, Union
from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import json
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """
    Application configuration loaded from environment variables and/or backend/.env.
    Provides safe defaults for local development.
    """
    APP_NAME: str = "LSR Platform Scrutiny API"
    APP_VERSION: str = "0.1.0"
    # APP_ENV is canonical; ENVIRONMENT is accepted because deploy files used it (ADR-0003).
    APP_ENV: str = Field(default="development", validation_alias=AliasChoices("APP_ENV", "ENVIRONMENT"))
    DEBUG: bool = False
    PORT: int = 8000
    HOST: str = "0.0.0.0"
    API_V1_PREFIX: str = "/api/v1"

    # CORS configuration
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Supabase — set in backend/.env; never hardcode a real project URL here.
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_AUDIENCE: str = "authenticated"
    DATABASE_URL: str = ""

    # AI Configuration
    AI_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.8-flash"
    # Tried in order when the primary model is overloaded, retired or times out (P1-11).
    GEMINI_FALLBACK_MODELS: str = "gemini-3.5-flash"
    GEMINI_TIMEOUT_SECONDS: float = 45.0         # one attempt
    GEMINI_TOTAL_BUDGET_SECONDS: float = 100.0   # all attempts and models together; the request is synchronous (R-21)
    GEMINI_RETRIES: int = 2  # extra attempts per model on 503 / 429

    # OCR for scanned pages (P1-04). Tesseract is built into PyMuPDF; it needs tam/eng
    # .traineddata files in TESSDATA_DIR (default backend/tessdata, see app/tools/fetch_tessdata.py).
    TESSDATA_DIR: str = ""
    OCR_TESSERACT_LANGS: str = "tam+eng"
    # "gemini" sends scanned page images to Google for reading. Off by default: client documents
    # may go to a cloud service only after the advocate's data-handling decision (P1-09).
    OCR_CLOUD_ENGINE: str = ""
    OCR_CLOUD_TIMEOUT_SECONDS: float = 90.0

    model_config = SettingsConfigDict(
        env_file=[str(BACKEND_DIR / ".env"), ".env"],
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        raw_list: List[str] = []
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                try:
                    parsed = json.loads(v)
                    raw_list = parsed if isinstance(parsed, list) else [v]
                except Exception:
                    raw_list = [v]
            else:
                raw_list = [origin.strip() for origin in v.split(",") if origin.strip()]
        elif isinstance(v, list):
            raw_list = [str(x) for x in v]
        else:
            raw_list = ["http://localhost:3000", "http://127.0.0.1:3000"]

        normalized = set()
        for origin in raw_list:
            clean = origin.strip().rstrip("/")
            if clean:
                normalized.add(clean)
        return list(normalized) if normalized else ["http://localhost:3000", "http://127.0.0.1:3000"]

    @field_validator("APP_ENV", mode="before")
    @classmethod
    def normalize_app_env(cls, v: str) -> str:
        return (str(v or "development")).strip().lower()

    @model_validator(mode="after")
    def force_safe_production_defaults(self) -> "Settings":
        # Debug behaviour (e.g. returning confirmation links) must never run in production.
        if self.APP_ENV == "production":
            self.DEBUG = False
        return self

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"


settings = Settings()
