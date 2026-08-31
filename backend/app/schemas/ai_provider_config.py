"""Schemas for project AI provider and prompt settings."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

AiProvider = Literal["mock", "openai_compatible", "ollama"]


class AiProviderConfigBase(BaseModel):
    """Shared AI provider fields."""

    name: str = Field(min_length=1, max_length=120)
    provider: AiProvider = "mock"
    endpoint_url: HttpUrl | None = None
    model_identifier: str | None = Field(default=None, max_length=200)
    credential_ref: str | None = Field(default=None, max_length=500)
    temperature_milli: int = Field(default=200, ge=0, le=2000)
    system_prompt: str | None = Field(default=None, max_length=20_000)
    prompt_templates: dict[str, str] = Field(default_factory=dict)
    is_default: bool = False


class AiProviderConfigCreate(AiProviderConfigBase):
    """Create a project AI provider configuration."""


class AiProviderConfigUpdate(BaseModel):
    """Update a project AI provider configuration."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    provider: AiProvider | None = None
    endpoint_url: HttpUrl | None = None
    model_identifier: str | None = Field(default=None, max_length=200)
    credential_ref: str | None = Field(default=None, max_length=500)
    temperature_milli: int | None = Field(default=None, ge=0, le=2000)
    system_prompt: str | None = Field(default=None, max_length=20_000)
    prompt_templates: dict[str, str] | None = None
    is_default: bool | None = None


class AiProviderConfigRead(AiProviderConfigBase):
    """Persisted AI provider configuration."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime
