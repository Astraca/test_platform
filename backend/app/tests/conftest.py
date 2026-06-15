import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db_session
from app.db.base import Base
from app.main import app
from app.models import (
    AiRecord,
    ApiSpec,
    CodeScanRun,
    Endpoint,
    Environment,
    Fixture,
    Project,
    QualityMetric,
    Report,
    TestCase,
    TestPack,
    TestResult,
    TestRun,
    TestStep,
    TestSuite,
    TestSuiteCase,
)


@pytest.fixture(autouse=True)
def _runner_ready() -> Generator[None]:
    """Enable RUNNER_READY for all tests by default.

    Tests that need to verify the 501-not-implemented behaviour can
    monkeypatch ``app.core.config.get_settings().runner_ready`` to False.
    """
    os.environ["RUNNER_READY"] = "true"
    # Invalidate the cached settings so the env var takes effect.
    from app.core.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def db_session() -> Generator[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    with testing_session_local() as session:
        yield session

    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient]:
    def override_get_db_session() -> Generator[Session]:
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


__all__ = [
    "AiRecord",
    "ApiSpec",
    "CodeScanRun",
    "Endpoint",
    "Environment",
    "Fixture",
    "Project",
    "QualityMetric",
    "Report",
    "TestPack",
    "TestCase",
    "TestResult",
    "TestRun",
    "TestStep",
    "TestSuite",
    "TestSuiteCase",
]
