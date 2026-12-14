"""
Application configuration module.
"""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, PostgresDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_ENV_FILE = _PROJECT_ROOT / ".env"
_BACKEND_ENV_FILE = _PROJECT_ROOT / "backend" / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_ENV_FILE, _BACKEND_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    PROJECT_NAME: str = "AI Resume Screening System"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = Field(default="development")
    DEBUG: bool = Field(default=False)

    SECRET_KEY: str = Field(..., description="Used to sign JWTs. Must be set via env var.")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    BACKEND_CORS_ORIGINS: List[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = Field(..., description="Must be set via env var, never hardcoded.")
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "resume_screening"
    DATABASE_URL: PostgresDsn | None = None

    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0

    CELERY_BROKER_URL: str | None = None
    CELERY_RESULT_BACKEND: str | None = None

    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_RESUME_EXTENSIONS: List[str] = Field(default_factory=lambda: [".pdf", ".docx"])
    UPLOAD_DIR: str = "uploads"

    RATE_LIMIT_PER_MINUTE: int = 60  # legacy placeholder from Milestone 1; real limits are set per endpoint
    RATE_LIMIT_ENABLED: bool = True
    # Separate Redis DB from Celery's (0), so limiter keys never mix with task queues.
    RATE_LIMIT_REDIS_DB: int = 1
    # Analytics cache (Milestone 13): its own Redis DB, so it never mixes with Celery (0) or the limiter (1).
    ANALYTICS_REDIS_DB: int = 2
    # Safety net: entries expire on their own even if an invalidation is ever missed.
    ANALYTICS_CACHE_TTL_SECONDS: int = 300
    # Most applicants one Excel export will contain (best-ranked first); the file says when it truncates.
    EXPORT_MAX_ROWS: int = 5000

    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100

    # --- Embeddings / semantic search (Milestone 6) ---
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384

    # --- LLM-based insights (Milestone 9) ---
    GEMINI_API_KEY: str = Field(default="")
    GEMINI_MODEL_NAME: str = "gemini-3.5-flash-lite"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def assemble_db_url(cls, v: str | None, info) -> str:
        if isinstance(v, str) and v:
            return v
        data = info.data
        return (
            f"postgresql+psycopg://{data.get('POSTGRES_USER')}:"
            f"{data.get('POSTGRES_PASSWORD')}@{data.get('POSTGRES_HOST')}:"
            f"{data.get('POSTGRES_PORT')}/{data.get('POSTGRES_DB')}"
        )

    @field_validator("CELERY_BROKER_URL", mode="before")
    @classmethod
    def assemble_celery_broker(cls, v: str | None, info) -> str:
        if isinstance(v, str) and v:
            return v
        data = info.data
        return f"redis://{data.get('REDIS_HOST')}:{data.get('REDIS_PORT')}/{data.get('REDIS_DB')}"

    @field_validator("CELERY_RESULT_BACKEND", mode="before")
    @classmethod
    def assemble_celery_backend(cls, v: str | None, info) -> str:
        if isinstance(v, str) and v:
            return v
        data = info.data
        return f"redis://{data.get('REDIS_HOST')}:{data.get('REDIS_PORT')}/{data.get('REDIS_DB')}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
