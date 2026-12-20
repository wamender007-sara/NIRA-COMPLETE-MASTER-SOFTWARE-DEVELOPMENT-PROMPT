"""Application settings loaded from environment variables or .env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized dual-edition configuration (Local Edition & Cloud Edition)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    nira_edition: Literal["local", "cloud"] = "local"
    app_env: str = "development"
    app_name: str = "NIRA"
    api_v1_prefix: str = "/api/v1"

    # Security
    jwt_secret_key: str = Field(
        default="nira-dev-only-secret-key-change-in-production-64-chars-minimum-ok"
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Database
    database_url: str = "sqlite:///./storage/nira_local.db"

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_postgres_driver(cls, v: str) -> str:
        if isinstance(v, str):
            if v.startswith("postgres://"):
                return "postgresql+psycopg://" + v[len("postgres://") :]
            if v.startswith("postgresql://"):
                return "postgresql+psycopg://" + v[len("postgresql://") :]
        return v

    # Storage
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_root: str = "./storage/files"
    max_upload_size_mb: int = 50

    # S3 / MinIO
    s3_bucket: str = "nira-documents"
    s3_region: str = "us-east-1"
    s3_endpoint_url: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""

    # Workers
    redis_url: str = ""
    celery_broker_url: str = ""
    celery_result_backend: str = ""

    # AI Providers
    default_ai_provider: Literal["auto", "gemini", "openai", "ollama", "local"] = "auto"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    # Security & Retention
    rate_limit_requests_per_minute: int = 240
    default_retention_days: int = 365
    clamav_host: str = ""
    clamav_port: int = 3310
    log_dir: str = "./storage/logs"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    def ensure_local_dirs(self) -> None:
        """Create local storage and log directories if running in local mode."""
        Path(self.local_storage_root).mkdir(parents=True, exist_ok=True)
        Path(self.log_dir).mkdir(parents=True, exist_ok=True)
        if self.database_url.startswith("sqlite:///"):
            db_path = Path(self.database_url.replace("sqlite:///", "", 1))
            db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_local_dirs()
    return settings
