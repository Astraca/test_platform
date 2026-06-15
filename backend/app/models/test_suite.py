"""Test suite ORM models."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Return the current UTC datetime."""
    return datetime.now(UTC)


class TestSuite(Base):
    """A collection of test cases."""

    __tablename__ = "test_suites"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False, default="manual")
    suite_type: Mapped[str] = mapped_column(String(50), nullable=False, default="custom")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    stop_on_failure: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    suite_variables: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    setup_steps: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    teardown_steps: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    @property
    def case_count(self) -> int:
        """Return the number of case links."""
        return len(self.case_links)

    project: Mapped["Project"] = relationship(back_populates="test_suites")
    case_links: Mapped[list["TestSuiteCase"]] = relationship(
        back_populates="suite",
        cascade="all, delete-orphan",
        order_by="TestSuiteCase.execution_order",
    )


class TestSuiteCase(Base):
    """Association between a suite and a test case."""

    __tablename__ = "test_suite_cases"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    suite_id: Mapped[int] = mapped_column(
        ForeignKey("test_suites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    test_case_id: Mapped[int] = mapped_column(
        ForeignKey("test_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_order: Mapped[int] = mapped_column(Integer, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    suite: Mapped[TestSuite] = relationship(back_populates="case_links")
    test_case: Mapped["TestCase"] = relationship(back_populates="suite_links")


from app.models.project import Project  # noqa: E402
from app.models.test_case import TestCase  # noqa: E402
