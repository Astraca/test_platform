"""Endpoint schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

HttpMethod = Literal["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]


class EndpointBase(BaseModel):
    """Shared endpoint fields."""

    method: HttpMethod
    path: str = Field(min_length=1, max_length=500)
    summary: str | None = Field(default=None, max_length=300)
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    request_schema: dict[str, Any] = Field(default_factory=dict)
    response_schema: dict[str, Any] = Field(default_factory=dict)
    auth_required: bool = False
    enabled: bool = True


class EndpointCreate(EndpointBase):
    """Payload for manually creating an endpoint."""


class EndpointUpdate(BaseModel):
    """Payload for updating an endpoint."""

    method: HttpMethod | None = None
    path: str | None = Field(default=None, min_length=1, max_length=500)
    summary: str | None = Field(default=None, max_length=300)
    description: str | None = None
    tags: list[str] | None = None
    request_schema: dict[str, Any] | None = None
    response_schema: dict[str, Any] | None = None
    auth_required: bool | None = None
    enabled: bool | None = None


class EndpointRead(EndpointBase):
    """Endpoint response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    api_spec_id: int | None
    created_at: datetime
    updated_at: datetime
