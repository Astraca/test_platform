"""Project request and response schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectBase(BaseModel):
    """Shared project fields."""

    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    project_type: str = Field(default="generic_api", min_length=1, max_length=50)
    repo_url: str | None = Field(default=None, max_length=500)
    backend_base_url: str | None = Field(default=None, max_length=500)
    frontend_base_url: str | None = Field(default=None, max_length=500)


class ProjectCreate(ProjectBase):
    """Payload for creating a project."""


class ProjectUpdate(BaseModel):
    """Payload for updating a project."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    project_type: str | None = Field(default=None, min_length=1, max_length=50)
    repo_url: str | None = Field(default=None, max_length=500)
    backend_base_url: str | None = Field(default=None, max_length=500)
    frontend_base_url: str | None = Field(default=None, max_length=500)


class ProjectRead(ProjectBase):
    """Project response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class ProjectOverview(BaseModel):
    """Project quality overview placeholder response."""

    project: ProjectRead
    environment_count: int
