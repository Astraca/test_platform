"""Unit tests for Quality Dashboard API."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import (
    Endpoint,
    Project,
    TestCase,
    TestResult,
    TestRun,
    TestStep,
)


@pytest.fixture
def quality_project(db_session: Session) -> Project:
    """Create a project with test data for quality metrics."""
    p = Project(
        name="quality-project",
        project_type="generic_api",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(p)
    db_session.commit()
    return p


@pytest.fixture
def quality_endpoints(db_session: Session, quality_project: Project) -> list[Endpoint]:
    """Create endpoints for coverage metric."""
    eps = []
    for i in range(5):
        ep = Endpoint(
            project_id=quality_project.id,
            method="GET",
            path=f"/api/endpoint{i}",
            enabled=True,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        db_session.add(ep)
        eps.append(ep)
    db_session.commit()
    return eps


@pytest.fixture
def quality_test_cases(
    db_session: Session,
    quality_project: Project,
    quality_endpoints: list[Endpoint],
) -> list[TestCase]:
    """Create test cases with steps."""
    cases = []
    for i in range(3):
        tc = TestCase(
            project_id=quality_project.id,
            endpoint_id=quality_endpoints[i].id,
            name=f"test case {i}",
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
            name="step",
            method="GET",
            path=quality_endpoints[i].path,
            assertions=[
                {"type": "status_code", "operator": "eq", "expected": 200}
            ],
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        db_session.add(step)
        db_session.commit()
        cases.append(tc)
    return cases


@pytest.fixture
def quality_test_run(
    db_session: Session,
    quality_project: Project,
    quality_test_cases: list[TestCase],
) -> TestRun:
    """Create a completed test run with results."""
    run = TestRun(
        project_id=quality_project.id,
        name="quality run",
        status="passed",
        total_count=3,
        passed_count=2,
        failed_count=1,
        started_at=datetime.now(UTC),
        finished_at=datetime.now(UTC),
        created_at=datetime.now(UTC),
    )
    db_session.add(run)
    db_session.commit()

    # Create results
    for i, tc in enumerate(quality_test_cases):
        status = "passed" if i < 2 else "failed"
        result = TestResult(
            test_run_id=run.id,
            test_case_id=tc.id,
            status=status,
            response_status_code=200 if i < 2 else 500,
            response_time_ms=100.0 + i * 50,
            assertion_results=[
                {
                    "type": "status_code",
                    "passed": i < 2,
                    "operator": "eq",
                    "expected": 200,
                    "actual": 200 if i < 2 else 500,
                }
            ],
            started_at=datetime.now(UTC),
            finished_at=datetime.now(UTC),
        )
        db_session.add(result)
    db_session.commit()
    return run


# ── overview ────────────────────────────────────────────────────────────────


def test_get_project_overview(
    client: TestClient,
    quality_project: Project,
    quality_test_run: TestRun,
):
    """GET overview returns computed quality metrics."""
    response = client.get(f"/api/projects/{quality_project.id}/overview")
    assert response.status_code == 200
    data = response.json()
    assert data["project_id"] == quality_project.id
    assert data["total_test_cases"] >= 3
    assert data["total_test_runs"] >= 1
    assert data["last_run_id"] is not None
    assert data["endpoint_count"] >= 0
    assert "pass_rate" in data
    assert "fail_rate" in data


def test_get_overview_project_not_found(client: TestClient):
    """Non-existent project returns 404."""
    response = client.get("/api/projects/9999/overview")
    assert response.status_code == 404


def test_get_overview_empty_project(client: TestClient, db_session: Session):
    """Empty project returns zeros, not errors."""
    p = Project(
        name="empty-project",
        project_type="generic_api",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(p)
    db_session.commit()

    response = client.get(f"/api/projects/{p.id}/overview")
    assert response.status_code == 200
    data = response.json()
    assert data["total_test_cases"] == 0
    assert data["total_test_runs"] == 0
    assert data["pass_rate"] is None


# ── trend ───────────────────────────────────────────────────────────────────


def test_get_quality_trend(
    client: TestClient,
    quality_project: Project,
    quality_test_run: TestRun,
):
    """GET trend returns run history points."""
    response = client.get(f"/api/projects/{quality_project.id}/quality-trend")
    assert response.status_code == 200
    data = response.json()
    assert data["project_id"] == quality_project.id
    assert len(data["points"]) >= 1
    point = data["points"][0]
    assert "pass_rate" in point
    assert "total_count" in point


def test_get_trend_project_not_found(client: TestClient):
    """Non-existent project returns 404."""
    response = client.get("/api/projects/9999/quality-trend")
    assert response.status_code == 404


# ── overview includes endpoint_coverage ──────────────────────────────────────


def test_overview_endpoint_coverage(
    client: TestClient,
    quality_project: Project,
    quality_endpoints: list[Endpoint],
    quality_test_cases: list[TestCase],
):
    """Overview should reflect endpoint coverage when tests are linked."""
    response = client.get(f"/api/projects/{quality_project.id}/overview")
    assert response.status_code == 200
    data = response.json()
    # 5 endpoints, 3 have test cases
    assert data["endpoint_count"] >= 5
    assert data["endpoints_with_tests"] >= 3
    if data["endpoint_count"] > 0:
        assert data["endpoint_coverage"] is not None
