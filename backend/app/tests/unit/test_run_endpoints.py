"""Unit tests for shortcut run endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Environment, Project, TestCase, TestStep, TestSuite, TestSuiteCase


@pytest.fixture
def run_proj(db_session: Session) -> Project:
    p = Project(
        name="run-proj", project_type="generic_api",
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )
    db_session.add(p)
    db_session.commit()
    return p


@pytest.fixture
def run_env(db_session: Session, run_proj: Project) -> Environment:
    env = Environment(
        project_id=run_proj.id, name="default-env",
        base_url="http://test.local", is_default=True,
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )
    db_session.add(env)
    db_session.commit()
    return env


@pytest.fixture
def run_case(db_session: Session, run_proj: Project) -> TestCase:
    tc = TestCase(
        project_id=run_proj.id, name="runnable case", status="approved",
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )
    db_session.add(tc)
    db_session.commit()
    step = TestStep(
        test_case_id=tc.id, step_order=1, name="s1", method="GET", path="/",
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )
    db_session.add(step)
    db_session.commit()
    return tc


@pytest.fixture
def run_suite(
    db_session: Session, run_proj: Project, run_case: TestCase,
) -> TestSuite:
    s = TestSuite(
        project_id=run_proj.id, name="runnable suite",
        created_at=datetime.now(UTC), updated_at=datetime.now(UTC),
    )
    db_session.add(s)
    db_session.commit()
    link = TestSuiteCase(
        suite_id=s.id, test_case_id=run_case.id,
        execution_order=1, enabled=True,
    )
    db_session.add(link)
    db_session.commit()
    return s


def test_run_single_case(
    client: TestClient,
    run_proj: Project,
    run_env: Environment,
    run_case: TestCase,
):
    """POST /api/test-cases/{id}/run executes a single case."""
    resp = client.post(f"/api/test-cases/{run_case.id}/run")
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] in ("passed", "failed", "error")
    assert data["total_count"] >= 1


def test_run_case_runner_not_ready(
    client: TestClient,
    run_case: TestCase,
    monkeypatch: pytest.MonkeyPatch,
):
    """POST /api/test-cases/{id}/run returns 501 when runner is not ready."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "runner_ready", False)
    resp = client.post(f"/api/test-cases/{run_case.id}/run")
    assert resp.status_code == 501
    assert "尚未接入" in resp.json()["detail"]


def test_run_case_not_found(client: TestClient):
    """POST /api/test-cases/9999/run returns 404."""
    resp = client.post("/api/test-cases/9999/run")
    assert resp.status_code == 404


def test_run_suite(
    client: TestClient,
    run_proj: Project,
    run_env: Environment,
    run_suite: TestSuite,
):
    """POST /api/test-suites/{id}/run executes all cases in a suite."""
    resp = client.post(f"/api/test-suites/{run_suite.id}/run")
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] in ("passed", "failed", "error")


def test_run_suite_runner_not_ready(
    client: TestClient,
    run_suite: TestSuite,
    monkeypatch: pytest.MonkeyPatch,
):
    """POST /api/test-suites/{id}/run returns 501 when runner is not ready."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "runner_ready", False)
    resp = client.post(f"/api/test-suites/{run_suite.id}/run")
    assert resp.status_code == 501
    assert "尚未接入" in resp.json()["detail"]


def test_run_suite_not_found(client: TestClient):
    """POST /api/test-suites/9999/run returns 404."""
    resp = client.post("/api/test-suites/9999/run")
    assert resp.status_code == 404
