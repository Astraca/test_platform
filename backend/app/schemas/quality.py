"""Quality metric and dashboard schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class QualityMetricRead(BaseModel):
    """Quality metric response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    test_run_id: int | None = None
    metric_name: str
    metric_value: float
    metric_unit: str | None = None
    dimension: str | None = None
    recorded_at: datetime


class ProjectQualityOverview(BaseModel):
    """Aggregated quality overview for a project."""

    project_id: int
    project_name: str
    total_test_cases: int = 0
    approved_test_cases: int = 0
    total_test_runs: int = 0
    last_run_id: int | None = None
    last_run_status: str | None = None
    pass_rate: float | None = None
    fail_rate: float | None = None
    endpoint_count: int = 0
    endpoints_with_tests: int = 0
    endpoint_coverage: float | None = None
    avg_response_time_ms: float | None = None
    p95_response_time_ms: float | None = None
    slow_endpoint_count: int = 0
    total_assertions: int = 0
    passed_assertions: int = 0
    assertion_pass_rate: float | None = None


class QualityTrendPoint(BaseModel):
    """A single data point in a quality trend."""

    run_id: int
    run_name: str
    started_at: datetime | None = None
    pass_rate: float | None = None
    total_count: int = 0
    passed_count: int = 0
    failed_count: int = 0


class QualityTrend(BaseModel):
    """Quality trend over recent test runs."""

    project_id: int
    points: list[QualityTrendPoint] = []
