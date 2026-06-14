"""Report schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ReportType = Literal["test_run", "test_suite", "project_summary", "code_scan"]


class ReportCreate(BaseModel):
    """Payload for generating a report."""

    report_type: ReportType = "test_run"
    title: str | None = Field(default=None, max_length=200)


class ReportRead(BaseModel):
    """Report response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    test_run_id: int | None = None
    report_type: str
    title: str
    content: str
    format: str
    generated_at: datetime
