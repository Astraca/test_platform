"""Schemas for project-owned integration configurations."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class IntegrationConfigCreate(BaseModel):
    """Create a configuration from a template or manual editor."""

    integration_id: str = Field(min_length=1, max_length=80)
    action_id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    source: Literal["template", "manual", "ai_generated"] = "manual"
    content_format: str = Field(default="json", min_length=1, max_length=20)
    template_path: str | None = Field(default=None, max_length=500)
    content: dict[str, object] = Field(default_factory=dict)
    description: str | None = None


class IntegrationConfigRead(IntegrationConfigCreate):
    """Persisted integration configuration response."""

    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime


class IntegrationTemplateRead(BaseModel):
    """A safe, repository-local configuration template."""

    path: str
    name: str
    content_format: str
    content: dict[str, object]
