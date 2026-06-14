"""Test suite schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SuiteSource = Literal["manual", "testpack", "ai_generated", "imported"]


class TestSuiteBase(BaseModel):
    """Shared test suite fields."""

    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    source: SuiteSource = "manual"
    tags: list[str] = Field(default_factory=list)
    suite_variables: dict[str, Any] = Field(default_factory=dict)
    setup_steps: list[dict[str, Any]] = Field(default_factory=list)
    teardown_steps: list[dict[str, Any]] = Field(default_factory=list)


class TestSuiteCreate(TestSuiteBase):
    """Payload for creating a test suite."""


class TestSuiteUpdate(BaseModel):
    """Payload for updating a test suite."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    source: SuiteSource | None = None
    tags: list[str] | None = None
    suite_variables: dict[str, Any] | None = None
    setup_steps: list[dict[str, Any]] | None = None
    teardown_steps: list[dict[str, Any]] | None = None


class TestSuiteCaseAdd(BaseModel):
    """Payload for adding a test case to a suite."""

    test_case_id: int
    execution_order: int | None = Field(default=None, ge=1)
    enabled: bool = True


class TestSuiteCaseReorderItem(BaseModel):
    """A single suite case reorder item."""

    test_case_id: int
    execution_order: int = Field(ge=1)
    enabled: bool | None = None


class TestSuiteCaseRead(BaseModel):
    """Suite case association response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    suite_id: int
    test_case_id: int
    execution_order: int
    enabled: bool


class TestSuiteRead(TestSuiteBase):
    """Test suite response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    case_links: list[TestSuiteCaseRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
