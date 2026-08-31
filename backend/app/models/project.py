"""Project ORM model."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Return the current UTC datetime."""
    return datetime.now(UTC)


class Project(Base):
    """A system under test managed by the platform."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    project_type: Mapped[str] = mapped_column(String(50), nullable=False, default="generic_api")
    repo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    backend_base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    frontend_base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    environments: Mapped[list["Environment"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    api_specs: Mapped[list["ApiSpec"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    endpoints: Mapped[list["Endpoint"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    test_cases: Mapped[list["TestCase"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    test_suites: Mapped[list["TestSuite"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    test_runs: Mapped[list["TestRun"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    quality_metrics: Mapped[list["QualityMetric"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    code_scans: Mapped[list["CodeScanRun"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    ai_records: Mapped[list["AiRecord"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    fixtures: Mapped[list["Fixture"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    integration_configs: Mapped[list["IntegrationConfig"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    integration_runtime_configs: Mapped[list["IntegrationRuntimeConfig"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    ai_provider_configs: Mapped[list["AiProviderConfig"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )


from app.models.ai_provider_config import AiProviderConfig  # noqa: E402
from app.models.ai_record import AiRecord  # noqa: E402
from app.models.api_spec import ApiSpec  # noqa: E402
from app.models.code_scan import CodeScanRun  # noqa: E402
from app.models.endpoint import Endpoint  # noqa: E402
from app.models.environment import Environment  # noqa: E402
from app.models.fixture import Fixture  # noqa: E402
from app.models.integration_config import IntegrationConfig  # noqa: E402
from app.models.integration_runtime_config import IntegrationRuntimeConfig  # noqa: E402
from app.models.quality_metric import QualityMetric  # noqa: E402
from app.models.test_case import TestCase  # noqa: E402
from app.models.test_run import TestRun  # noqa: E402
from app.models.test_suite import TestSuite  # noqa: E402
