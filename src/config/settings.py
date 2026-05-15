"""Pydantic-backed, typed settings for the application.

Rules:
  - All environment variables live here. Never scatter `os.getenv` through
    the codebase.
  - Required keys are marked required (no default). The process refuses to
    start if they are missing — fail fast.
  - Comma-separated list fields (`cors_allowed_origins`, `trusted_hosts`)
    are parsed by a validator so each layer gets a real list.
  - `get_settings()` is cached — the Settings instance is a singleton per
    process. Use it anywhere you need config; inject it via the DI
    container where a class depends on configuration.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


Environment = Literal["development", "staging", "production", "test"]


def _parse_csv(value: str | list[str] | None) -> list[str]:
    """Accept a comma-separated string or an already-parsed list."""
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [v.strip() for v in value if str(v).strip()]
    return [v.strip() for v in str(value).split(",") if v.strip()]


class Settings(BaseSettings):
    """Application configuration. One instance per process (see `get_settings`)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------
    version: str = Field(default="unknown", validation_alias="VERSION")
    environment: Environment = Field(default="development", validation_alias="ENVIRONMENT")
    app_env: str = Field(default="development", validation_alias="APP_ENV")

    # ------------------------------------------------------------------
    # Server
    # ------------------------------------------------------------------
    server_host: str = Field(default="0.0.0.0", validation_alias="SERVER_HOST")
    server_port: int = Field(default=5000, validation_alias="SERVER_PORT")
    server_workers: int | None = Field(default=None, validation_alias="SERVER_WORKERS")

    # ------------------------------------------------------------------
    # Security — CORS / Trusted Hosts
    # ------------------------------------------------------------------
    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:8000"],
        validation_alias="CORS_ALLOWED_ORIGINS",
    )
    trusted_hosts: list[str] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1"],
        validation_alias="TRUSTED_HOSTS",
    )

    # ------------------------------------------------------------------
    # Database
    # ------------------------------------------------------------------
    db_type: str = Field(default="postgres", validation_alias="DB_TYPE")
    database_url: str = Field(
        default="",
        validation_alias=AliasChoices("DATABASE_URL", "POSTGRE_CONNECTION_STRING"),
    )
    query_manager_path: str = Field(default="queries", validation_alias="QUERY_MANAGER_PATH")

    # ------------------------------------------------------------------
    # Redis
    # ------------------------------------------------------------------
    redis_url: str = Field(default="redis://localhost:6379", validation_alias="REDIS_URL")

    # ------------------------------------------------------------------
    # Azure Blob Storage (optional)
    # ------------------------------------------------------------------
    azure_storage_connection_string: str = Field(
        default="", validation_alias="AZURE_STORAGE_CONNECTION_STRING"
    )
    azure_storage_container_name: str = Field(
        default="", validation_alias="AZURE_STORAGE_CONTAINER_NAME"
    )

    # ------------------------------------------------------------------
    # AWS S3 (optional)
    # ------------------------------------------------------------------
    aws_access_key_id: str = Field(default="", validation_alias="AWS_ACCESS_KEY_ID")
    aws_secret_access_key: str = Field(default="", validation_alias="AWS_SECRET_ACCESS_KEY")
    aws_default_region: str = Field(default="", validation_alias="AWS_DEFAULT_REGION")

    # ------------------------------------------------------------------
    # OpenAI (optional)
    # ------------------------------------------------------------------
    openai_api_key: str = Field(default="", validation_alias="OPENAI_API_KEY")
    model_name: str = Field(default="gpt-4o", validation_alias="MODEL_NAME")
    temperature: float = Field(default=0.0, validation_alias="TEMPERATURE")
    max_tokens: int = Field(default=8000, validation_alias="MAX_TOKENS")
    ai_enabled: bool = Field(default=False, validation_alias="AI_ENABLED")

    # ------------------------------------------------------------------
    # Domain thresholds
    # ------------------------------------------------------------------
    ai_model_confidence_threshold: int = Field(
        default=75, validation_alias="AI_MODEL_CONFIDENCE_THRESHOLD"
    )
    fuzzy_matching_confidence_threshold: int = Field(
        default=80, validation_alias="FUZZY_MATCHING_CONFIDENCE_THRESHOLD"
    )

    # ------------------------------------------------------------------
    # Background worker
    # ------------------------------------------------------------------
    notification_recipient: str = Field(
        default="ops@example.com", validation_alias="NOTIFICATION_RECIPIENT"
    )

    # ------------------------------------------------------------------
    # Observability (optional)
    # ------------------------------------------------------------------
    otel_exporter_otlp_endpoint: str = Field(
        default="", validation_alias="OTEL_EXPORTER_OTLP_ENDPOINT"
    )
    otel_service_name: str = Field(
        default="fastapi-app", validation_alias="OTEL_SERVICE_NAME"
    )

    # ------------------------------------------------------------------
    # Security — Auth (OAuth2 Bearer JWT). Disabled by default so existing
    # endpoints keep working until a user opts in via AUTH_ENABLED=true.
    # ------------------------------------------------------------------
    auth_enabled: bool = Field(default=False, validation_alias="AUTH_ENABLED")
    jwt_issuer: str = Field(default="", validation_alias="JWT_ISSUER")
    jwt_audience: str = Field(default="", validation_alias="JWT_AUDIENCE")
    jwt_algorithm: str = Field(default="RS256", validation_alias="JWT_ALGORITHM")
    jwt_public_key: str = Field(default="", validation_alias="JWT_PUBLIC_KEY")
    jwt_jwks_url: str = Field(default="", validation_alias="JWT_JWKS_URL")

    # ------------------------------------------------------------------
    # Derived / helpers
    # ------------------------------------------------------------------
    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @field_validator("cors_allowed_origins", "trusted_hosts", mode="before")
    @classmethod
    def _split_csv_lists(cls, v: object) -> list[str]:
        return _parse_csv(v if isinstance(v, (str, list)) or v is None else str(v))

    @field_validator("ai_enabled", "auth_enabled", mode="before")
    @classmethod
    def _coerce_bool(cls, v: object) -> bool:
        if isinstance(v, bool):
            return v
        s = str(v).strip().lower()
        return s in {"1", "true", "yes", "on"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached singleton Settings instance."""
    return Settings()
