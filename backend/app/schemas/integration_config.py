"""Schemas for project-owned integration configurations."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class IntegrationConfigCreate(BaseModel):
    """Create a configuration from a template or manual editor."""

    integration_id: str = Field(min_length=1, max_length=80)
    action_id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    source: Literal["template", "manual", "ai_generated"] = "manual"
    content_format: str = Field(default="json", min_length=1, max_length=20)
    template_path: str | None = Field(default=None, max_length=500)
    csv_columns: list[str] = Field(default_factory=list, max_length=100)
    content: dict[str, object] = Field(default_factory=dict)
    description: str | None = None


class IntegrationConfigRead(IntegrationConfigCreate):
    """Persisted integration configuration response."""

    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime
    template_version: int
    review_status: Literal["pending_review", "approved", "rejected"]


class IntegrationConfigUpdate(BaseModel):
    """Update a project template and advance its content version."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    content: dict[str, object] | None = None
    csv_columns: list[str] | None = Field(default=None, max_length=100)
    description: str | None = None
    review_status: Literal["pending_review", "approved", "rejected"] | None = None


class IntegrationTemplateGenerateRequest(BaseModel):
    """Describe a batch data draft for a catalogued integration action."""

    integration_id: str = Field(min_length=1, max_length=80)
    action_id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    prompt: str = Field(min_length=3, max_length=1000)
    default_values: dict[str, Any] = Field(default_factory=dict)


class IntegrationTemplateRead(BaseModel):
    """A safe, repository-local configuration template."""

    path: str
    name: str
    content_format: str
    content: dict[str, object]
