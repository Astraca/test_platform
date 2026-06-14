"""AI schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

TaskType = Literal[
    "generate_test_cases",
    "summarize_failure",
    "summarize_quality",
    "suggest_assertions",
]
ReviewStatus = Literal["not_required", "pending_review", "accepted", "rejected"]


class GenerateTestCasesRequest(BaseModel):
    """Request to generate test cases from an endpoint."""

    project_id: int
    endpoint_id: int
    count: int = Field(default=3, ge=1, le=10)


class GenerateTestCasesResponse(BaseModel):
    """Response from test case generation."""

    ai_record_id: int
    case_count: int


class SummarizeFailureRequest(BaseModel):
    """Request to summarize a test failure."""

    test_result_id: int


class SummarizeFailureResponse(BaseModel):
    """Response from failure summarization."""

    ai_record_id: int
    phenomenon: str
    possible_causes: list[str]
    suggested_checks: list[str]
    test_case_issue_possible: bool
    system_issue_possible: bool


class AiRecordRead(BaseModel):
    """AI record response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    related_type: str | None = None
    related_id: int | None = None
    task_type: TaskType
    input_context: dict[str, Any] = Field(default_factory=dict)
    output_content: str | None = None
    parsed_output: dict[str, Any] | None = None
    review_status: ReviewStatus
    error_message: str | None = None
    created_at: datetime


class AiRecordReviewRequest(BaseModel):
    """Request to accept or reject an AI record."""

    action: Literal["accept", "reject"]
