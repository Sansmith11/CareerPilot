"""Typed application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Secrets are never logged or returned by APIs."""

    app_name: str = "CareerPilot API"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api"
    database_url: str = "postgresql+asyncpg://careerpilot:careerpilot@localhost:5432/careerpilot"
    jwt_secret_key: SecretStr = SecretStr("development-only-change-me")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0, le=1440)
    cors_origins: str = "http://localhost:5173"
    upload_dir: Path = Path("uploads")
    max_resume_size_bytes: int = 10 * 1024 * 1024
    agent_max_retries: int = 2
    vector_store_dir: Path = Path("vector_store")
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_device: str = "cpu"
    rag_chunk_size: int = 800
    rag_chunk_overlap: int = 120
    rag_llm_model: str = "gemini-3.8-flash"
    google_api_key: SecretStr | None = None
    mcp_server_url: str | None = None
    mcp_server_hostport: str | None = None
    generated_document_dir: Path = Path("generated_documents")
    career_generation_model: str = "gemini-3.8-flash"

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def use_async_postgres_driver(cls, value: str) -> str:
        """Convert managed Postgres URLs to SQLAlchemy's asyncpg URL form."""
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return "postgresql+asyncpg://" + value[len("postgres://"):]
            if value.startswith("postgresql://"):
                return "postgresql+asyncpg://" + value[len("postgresql://"):]
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Refuse the known development signing key in production."""
        if self.environment.lower() == "production":
            signing_key = self.jwt_secret_key.get_secret_value()
            if len(signing_key) < 32 or signing_key == "development-only-change-me":
                raise ValueError("Production requires a unique JWT_SECRET_KEY of at least 32 characters")
            if not self.database_url.startswith(("postgresql://", "postgresql+asyncpg://")):
                raise ValueError("Production DATABASE_URL must use PostgreSQL")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated browser origins for FastAPI middleware."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings so the app uses one consistent configuration."""
    return Settings()


settings = get_settings()
