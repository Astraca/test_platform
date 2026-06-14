"""Fixture schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FixtureType = Literal["file", "json", "text", "csv", "binary"]


class FixtureCreate(BaseModel):
    """Payload for creating a fixture."""

    name: str = Field(min_length=1, max_length=200)
    fixture_type: FixtureType = "json"
    json_content: str | None = None
    description: str | None = None


class FixtureRead(BaseModel):
    """Fixture response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    testpack_id: int | None = None
    name: str
    fixture_type: FixtureType
    file_path: str | None = None
    json_content: str | None = None
    content_hash: str | None = None
    description: str | None = None
    created_at: datetime
