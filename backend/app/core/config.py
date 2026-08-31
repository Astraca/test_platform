"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the backend service."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "Quality Test Platform"
    app_version: str = "0.1.0"
    app_env: str = Field(default="development", alias="APP_ENV")
    database_url: str = Field(
        # SQLite keeps the local development startup self-contained. Set
        # DATABASE_URL to PostgreSQL (or another supported database) in
        # deployment environments.
        default="sqlite:///./dev.db",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    ai_provider: str = Field(default="mock", alias="AI_PROVIDER")
    max_response_body_size: int = Field(default=200_000, alias="MAX_RESPONSE_BODY_SIZE")
    runner_ready: bool = Field(default=False, alias="RUNNER_READY")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
