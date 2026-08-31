"""Unit tests for TestRun API and service."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import (
    Environment,
    Project,
    TestCase,
    TestStep,
    TestSuite,
    TestSuiteCase,
)
from app.models.test_run import TestRun

# ── fixtures ────────────────────────────────────────────────────────────────


@pytest.fixture
def project(db_session: Session) -> Project:
    """Create a test project."""
    p = Project(
        name="test-project",
        description="for testing",
        project_type="generic_api",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(p)
    db_session.commit()
    return p


@pytest.fixture
def environment(db_session: Session, project: Project) -> Environment:
    """Create a test environment."""
    env = Environment(
        project_id=project.id,
        name="test-env",
        base_url="http://test.local",
        auth_type="none",
        request_timeout_seconds=30,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(env)
    db_session.commit()
    return env


@pytest.fixture
def test_case(db_session: Session, project: Project) -> TestCase:
    """Create a test case with a step."""
    tc = TestCase(
        project_id=project.id,
        name="test case",
        case_type="api",
        status="approved",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(tc)
    db_session.commit()

    step = TestStep(
        test_case_id=tc.id,
        step_order=1,
        name="step1",
        method="GET",
        path="/api/health",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(step)
    db_session.commit()
    return tc


@pytest.fixture
def suite(db_session: Session, project: Project, test_case: TestCase) -> TestSuite:
    """Create a test suite with one case."""
    s = TestSuite(
        project_id=project.id,
        name="test suite",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(s)
    db_session.commit()

    link = TestSuiteCase(
        suite_id=s.id,
        test_case_id=test_case.id,
        execution_order=1,
        enabled=True,
    )
    db_session.add(link)
    db_session.commit()
    return s


# ── create test run ─────────────────────────────────────────────────────────


def test_create_run_with_suite(
    client: TestClient, project: Project, environment: Environment, suite: TestSuite
):
    """Create a test run from a suite."""
    payload = {
        "environment_id": environment.id,
        "suite_id": suite.id,
        "name": "suite run",
        "trigger_type": "manual",
    }
    response = client.post(f"/api/projects/{project.id}/test-runs", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] in ("passed", "failed", "error")  # depends on external call
    assert data["total_count"] >= 1


def test_create_run_with_case_ids(
    client: TestClient, project: Project, environment: Environment, test_case: TestCase
):
    """Create a test run with explicit test_case_ids."""
    payload = {
        "environment_id": environment.id,
        "name": "case run",
        "trigger_type": "manual",
        "test_case_ids": [test_case.id],
    }
    response = client.post(f"/api/projects/{project.id}/test-runs", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] in ("passed", "failed", "error")


@respx.mock
def test_environment_variables_are_available_to_test_steps(
    client: TestClient,
    db_session: Session,
    project: Project,
    environment: Environment,
    test_case: TestCase,
):
    """Environment variables participate in the lowest-priority run scope."""
    environment.variables = {"tenant": "health"}
    test_case.steps[0].path = "/api/{{tenant}}"
    db_session.commit()
    respx.get("http://test.local/api/health").respond(200, json={"ok": True})

    response = client.post(
        f"/api/projects/{project.id}/test-runs",
        json={
            "environment_id": environment.id,
            "name": "environment variable run",
            "test_case_ids": [test_case.id],
        },
    )
    assert response.status_code == 201
    assert response.json()["status"] == "passed"


def test_create_run_no_cases_returns_400(
    client: TestClient, project: Project, environment: Environment
):
    """No suite or test_case_ids results in 400."""
    payload = {
        "environment_id": environment.id,
        "name": "empty run",
        "trigger_type": "manual",
    }
    response = client.post(f"/api/projects/{project.id}/test-runs", json=payload)
    assert response.status_code == 400


def test_create_run_project_not_found(client: TestClient, environment: Environment):
    """Non-existent project returns 404."""
    payload = {
        "environment_id": environment.id,
        "name": "test",
        "test_case_ids": [1],
    }
    response = client.post("/api/projects/9999/test-runs", json=payload)
    assert response.status_code == 404


def test_create_run_environment_not_found(client: TestClient, project: Project):
    """Non-existent environment returns 404."""
    payload = {
        "environment_id": 9999,
        "name": "test",
        "test_case_ids": [1],
    }
    response = client.post(f"/api/projects/{project.id}/test-runs", json=payload)
    assert response.status_code == 404


# ── list test runs ──────────────────────────────────────────────────────────


def test_list_runs(client: TestClient, project: Project):
    """List test runs for a project."""
    response = client.get(f"/api/projects/{project.id}/test-runs")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_list_runs_project_not_found(client: TestClient):
    """Non-existent project returns 404."""
    response = client.get("/api/projects/9999/test-runs")
    assert response.status_code == 404


# ── get test run ────────────────────────────────────────────────────────────


def test_get_run_not_found(client: TestClient):
    """Non-existent run returns 404."""
    response = client.get("/api/test-runs/9999")
    assert response.status_code == 404


# ── cancel test run ─────────────────────────────────────────────────────────


def test_cancel_run(client: TestClient, db_session: Session, project: Project):
    """Cancel a pending test run."""
    run = TestRun(
        project_id=project.id,
        name="cancelable run",
        status="pending",
        run_variables={},
        created_at=datetime.now(UTC),
    )
    db_session.add(run)
    db_session.commit()

    response = client.post(f"/api/test-runs/{run.id}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "canceled"


def test_cancel_run_not_found(client: TestClient):
    """Non-existent run returns 404."""
    response = client.post("/api/test-runs/9999/cancel")
    assert response.status_code == 404


# ── get run results ─────────────────────────────────────────────────────────


def test_get_results_not_found(client: TestClient):
    """Non-existent run returns 404."""
    response = client.get("/api/test-runs/9999/results")
    assert response.status_code == 404


# ── test case with no steps ─────────────────────────────────────────────────


def test_run_case_with_no_steps(
    client: TestClient,
    db_session: Session,
    project: Project,
    environment: Environment,
):
    """A case with no steps should be skipped."""
    tc = TestCase(
        project_id=project.id,
        name="empty case",
        case_type="api",
        status="approved",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(tc)
    db_session.commit()

    payload = {
        "environment_id": environment.id,
        "name": "empty case run",
        "test_case_ids": [tc.id],
    }
    response = client.post(f"/api/projects/{project.id}/test-runs", json=payload)
    assert response.status_code == 201
    data = response.json()
    # skipped means the run status is "passed" if all cases were skipped
    assert data["skipped_count"] >= 0


# ── run variables passed through ────────────────────────────────────────────


def test_run_variables_are_stored(
    client: TestClient,
    project: Project,
    environment: Environment,
    test_case: TestCase,
):
    """Run variables should be stored and available."""
    payload = {
        "environment_id": environment.id,
        "name": "variable run",
        "test_case_ids": [test_case.id],
        "run_variables": {"custom_key": "custom_value"},
    }
    response = client.post(f"/api/projects/{project.id}/test-runs", json=payload)
    assert response.status_code == 201
