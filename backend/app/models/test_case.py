"""Test case and step ORM models."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Return the current UTC datetime."""
    return datetime.now(UTC)


class TestCase(Base):
    """A reusable API or flow test case."""

    __tablename__ = "test_cases"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    endpoint_id: Mapped[int | None] = mapped_column(
        ForeignKey("endpoints.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    case_type: Mapped[str] = mapped_column(String(50), nullable=False, default="api")
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="P2")
    source: Mapped[str] = mapped_column(String(50), nullable=False, default="manual")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft")
    previous_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    preconditions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    project: Mapped["Project"] = relationship(back_populates="test_cases")
    endpoint: Mapped["Endpoint | None"] = relationship(back_populates="test_cases")
    steps: Mapped[list["TestStep"]] = relationship(
        back_populates="test_case",
        cascade="all, delete-orphan",
        order_by="TestStep.step_order",
    )
    suite_links: Mapped[list["TestSuiteCase"]] = relationship(
        back_populates="test_case",
        cascade="all, delete-orphan",
    )

    @property
    def step_count(self) -> int:
        """Return the number of test steps (computed from relationship)."""
        return len(self.steps)

    @property
    def endpoint_method(self) -> str | None:
        """Return the HTTP method of the associated endpoint."""
        return self.endpoint.method if self.endpoint else None

    @property
    def endpoint_path(self) -> str | None:
        """Return the path of the associated endpoint."""
        return self.endpoint.path if self.endpoint else None

    @property
    def endpoint_enabled(self) -> bool | None:
        """Return whether the associated endpoint is enabled (None if no endpoint)."""
        return self.endpoint.enabled if self.endpoint else None


class TestStep(Base):
    """A single executable step inside a test case."""

    __tablename__ = "test_steps"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    test_case_id: Mapped[int] = mapped_column(
        ForeignKey("test_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    path: Mapped[str] = mapped_column(String(500), nullable=False)
    headers: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    query_params: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    request_body: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    form_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    file_refs: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    assertions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    extractors: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    continue_on_failure: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    timeout_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    test_case: Mapped[TestCase] = relationship(back_populates="steps")


from app.models.endpoint import Endpoint  # noqa: E402
from app.models.project import Project  # noqa: E402
from app.models.test_suite import TestSuiteCase  # noqa: E402
