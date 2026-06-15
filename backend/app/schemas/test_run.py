"""Test run and test result schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

TriggerType = Literal["manual", "scheduled", "ci", "api"]
RunStatus = Literal["pending", "running", "passed", "failed", "canceled", "error"]
ResultStatus = Literal["pending", "running", "passed", "failed", "skipped", "error"]


# ── TestResult ──────────────────────────────────────────────────────────


class TestResultRead(BaseModel):
    """Test result response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    test_run_id: int
    test_case_id: int | None
    status: ResultStatus = "pending"
    request_snapshot: dict[str, Any] | None = None
    response_status_code: int | None = None
    response_headers: dict[str, Any] | None = None
    response_body_truncated: str | None = None
    response_time_ms: float | None = None
    assertion_results: list[dict[str, Any]] = Field(default_factory=list)
    extracted_variables: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


# ── TestRun ─────────────────────────────────────────────────────────────


class TestRunCreate(BaseModel):
    """Payload for creating a test run."""

    environment_id: int | None = None
    suite_id: int | None = None
    name: str = Field(min_length=1, max_length=200)
    trigger_type: TriggerType = "manual"
    run_variables: dict[str, Any] = Field(default_factory=dict)
    test_case_ids: list[int] | None = Field(default=None)


class TestRunRead(BaseModel):
    """Test run response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    environment_id: int | None
    environment_name: str | None = None
    suite_id: int | None
    suite_name: str | None = None
    name: str
    trigger_type: TriggerType
    status: RunStatus
    run_variables: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    total_count: int = 0
    passed_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    error_count: int = 0
    created_at: datetime
    results: list[TestResultRead] = Field(default_factory=list)


class TestRunListRead(BaseModel):
    """Test run list item schema (without results)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    environment_id: int | None
    environment_name: str | None = None
    suite_id: int | None
    suite_name: str | None = None
    name: str
    trigger_type: TriggerType
    status: RunStatus
    started_at: datetime | None = None
    finished_at: datetime | None = None
    total_count: int = 0
    passed_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    error_count: int = 0
    created_at: datetime
