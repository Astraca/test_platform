"""Project-owned AI provider and prompt configuration."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Return the current UTC datetime."""
    return datetime.now(UTC)


class AiProviderConfig(Base):
    """One configured AI endpoint and its project-specific prompt templates."""

    __tablename__ = "ai_provider_configs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, default="mock")
    endpoint_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    model_identifier: Mapped[str | None] = mapped_column(String(200), nullable=True)
    credential_ref: Mapped[str | None] = mapped_column(String(500), nullable=True)
    temperature_milli: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    system_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_templates: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    project: Mapped["Project"] = relationship(back_populates="ai_provider_configs")


from app.models.project import Project  # noqa: E402
