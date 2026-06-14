"""Test pack schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TestPackMetadata(BaseModel):
    """Parsed metadata.yaml content."""

    name: str
    version: str
    target_type: str
    description: str | None = None
    required_features: list[str] = Field(default_factory=list)


class TestPackCaseStep(BaseModel):
    """A single step definition inside a test pack case."""

    name: str
    method: str
    path: str
    headers: dict[str, Any] = Field(default_factory=dict)
    query_params: dict[str, Any] = Field(default_factory=dict)
    request_body: dict[str, Any] | None = None
    form_data: dict[str, Any] | None = None
    file_refs: dict[str, Any] | None = None
    assertions: list[dict[str, Any]] = Field(default_factory=list)
    extractors: list[dict[str, Any]] = Field(default_factory=list)
    continue_on_failure: bool = False
    timeout_seconds: int | None = None


class TestPackCaseDef(BaseModel):
    """A case definition from a test pack YAML."""

    name: str
    case_type: str = "api"
    priority: str = "P2"
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    steps: list[TestPackCaseStep] = Field(default_factory=list)


class TestPackSuiteDef(BaseModel):
    """A suite definition from a test pack YAML."""

    name: str
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    suite_variables: dict[str, Any] = Field(default_factory=dict)
    setup_steps: list[dict[str, Any]] = Field(default_factory=list)
    teardown_steps: list[dict[str, Any]] = Field(default_factory=list)
    cases: list[str] = Field(default_factory=list)  # case file names (without .yaml)


class TestPackManifest(BaseModel):
    """Complete parsed test pack manifest."""

    metadata: TestPackMetadata
    suites: list[TestPackSuiteDef] = Field(default_factory=list)
    cases: list[TestPackCaseDef] = Field(default_factory=list)


# ── API schemas ─────────────────────────────────────────────────────────


class TestPackRead(BaseModel):
    """Test pack response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    version: str
    description: str | None = None
    target_type: str
    source_path: str | None = None
    imported_at: datetime | None = None
    created_at: datetime


class TestPackImportRequest(BaseModel):
    """Request to import a test pack from disk."""

    pack_name: str = Field(min_length=1, max_length=120)


class TestPackApplyRequest(BaseModel):
    """Request to apply an imported test pack to a project."""

    pack_name: str = Field(min_length=1, max_length=120)
