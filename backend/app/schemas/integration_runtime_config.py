"""Schemas for integration runtime configuration files."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RuntimeConfigFormat = Literal["ini", "dotenv", "yaml", "toml"]


class IntegrationRuntimeConfigBase(BaseModel):
    """Fields shared by runtime config requests."""

    integration_id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    config_format: RuntimeConfigFormat
    content: str = Field(min_length=1, max_length=100_000)
    description: str | None = None


class IntegrationRuntimeConfigCreate(IntegrationRuntimeConfigBase):
    """Create a project integration runtime config."""


class IntegrationRuntimeConfigUpdate(BaseModel):
    """Update a project integration runtime config."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    config_format: RuntimeConfigFormat | None = None
    content: str | None = Field(default=None, min_length=1, max_length=100_000)
    description: str | None = None


class IntegrationRuntimeConfigRead(IntegrationRuntimeConfigBase):
    """Persisted runtime config response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime
