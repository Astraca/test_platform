"""Code scan schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ScanType = Literal["ruff", "pytest", "coverage", "frontend_lint", "custom"]
ScanStatus = Literal["pending", "running", "completed", "failed"]


class CodeScanCreate(BaseModel):
    """Payload for creating a code scan."""

    scan_type: ScanType = "ruff"
    target_path: str | None = Field(default=None, max_length=500)


class CodeScanRead(BaseModel):
    """Code scan response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    scan_type: ScanType
    target_path: str | None = None
    command: str
    status: ScanStatus
    stdout: str | None = None
    stderr: str | None = None
    issue_count: int = 0
    started_at: datetime | None = None
    finished_at: datetime | None = None
