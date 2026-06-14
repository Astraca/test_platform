"""API specification schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SpecType = Literal["openapi_json", "openapi_yaml", "manual"]


class ApiSpecImportRequest(BaseModel):
    """Payload for importing an API specification."""

    name: str = Field(min_length=1, max_length=120)
    spec_type: SpecType
    raw_content: str = Field(min_length=1)
    version: str | None = Field(default=None, max_length=80)


class ApiSpecRead(BaseModel):
    """API specification response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str
    spec_type: str
    content_hash: str
    version: str | None
    imported_at: datetime
    created_at: datetime


class ApiSpecImportResult(BaseModel):
    """API specification import result."""

    api_spec: ApiSpecRead
    endpoint_count: int


class PreviewEndpoint(BaseModel):
    """A single endpoint preview item."""

    method: str
    path: str
    tags: list[str] = Field(default_factory=list)
    summary: str | None = None
    description: str | None = None
    operation_id: str | None = None
    request_schema: dict = Field(default_factory=dict)
    response_schema: dict = Field(default_factory=dict)


class ApiSpecPreviewResponse(BaseModel):
    """OpenAPI preview response — parsed but not persisted."""

    title: str
    version: str | None = None
    endpoint_count: int
    endpoints: list[PreviewEndpoint] = Field(default_factory=list)
