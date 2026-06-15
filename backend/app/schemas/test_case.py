"""Test case schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.endpoint import HttpMethod

CaseType = Literal[
    "api",
    "flow",
    "auth",
    "file_upload",
    "boundary",
    "negative",
    "performance_basic",
    "e2e",
]
CaseSource = Literal["manual", "ai_generated", "imported", "testpack", "openapi_generated"]
CaseStatus = Literal["draft", "pending_review", "approved", "disabled"]


class TestStepBase(BaseModel):
    """Shared test step fields."""

    step_order: int = Field(ge=1)
    name: str = Field(min_length=1, max_length=200)
    method: HttpMethod
    path: str = Field(min_length=1, max_length=500)
    headers: dict[str, Any] = Field(default_factory=dict)
    query_params: dict[str, Any] = Field(default_factory=dict)
    request_body: dict[str, Any] = Field(default_factory=dict)
    form_data: dict[str, Any] = Field(default_factory=dict)
    file_refs: dict[str, Any] = Field(default_factory=dict)
    assertions: list[dict[str, Any]] = Field(default_factory=list)
    extractors: list[dict[str, Any]] = Field(default_factory=list)
    continue_on_failure: bool = False
    timeout_seconds: int | None = Field(default=None, ge=1, le=300)


class TestStepCreate(TestStepBase):
    """Payload for creating a test step."""


class TestStepRead(TestStepBase):
    """Test step response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    test_case_id: int
    created_at: datetime
    updated_at: datetime


class TestCaseBase(BaseModel):
    """Shared test case fields."""

    endpoint_id: int | None = None
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    case_type: CaseType = "api"
    priority: str = Field(default="P2", min_length=1, max_length=20)
    source: CaseSource = "manual"
    status: CaseStatus = "draft"
    tags: list[str] = Field(default_factory=list)
    preconditions: dict[str, Any] = Field(default_factory=dict)


class TestCaseCreate(TestCaseBase):
    """Payload for creating a test case."""

    steps: list[TestStepCreate] = Field(default_factory=list)

    @model_validator(mode="after")
    def default_ai_generated_status(self) -> "TestCaseCreate":
        """Force AI generated cases into review."""
        if self.source == "ai_generated":
            self.status = "pending_review"
        return self


class TestCaseUpdate(BaseModel):
    """Payload for updating a test case."""

    endpoint_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    case_type: CaseType | None = None
    priority: str | None = Field(default=None, min_length=1, max_length=20)
    source: CaseSource | None = None
    status: CaseStatus | None = None
    tags: list[str] | None = None
    preconditions: dict[str, Any] | None = None
    steps: list[TestStepCreate] | None = None

    @model_validator(mode="after")
    def default_ai_generated_status(self) -> "TestCaseUpdate":
        """Force AI generated cases into review when source is changed."""
        if self.source == "ai_generated":
            self.status = "pending_review"
        return self


class TestCaseRead(TestCaseBase):
    """Test case response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    endpoint_method: str | None = None
    endpoint_path: str | None = None
    endpoint_enabled: bool | None = None
    step_count: int = 0
    steps: list[TestStepRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class TestCaseListResponse(BaseModel):
    """Paginated test case list."""

    items: list[TestCaseRead]
    total: int
    page: int
    page_size: int
