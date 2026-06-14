"""Unit tests for AI module."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import (
    AiRecord,
    Endpoint,
    Project,
    TestResult,
    TestRun,
)


@pytest.fixture
def ai_project(db_session: Session) -> Project:
    """Create a project for AI testing."""
    p = Project(
        name="ai-project",
        project_type="generic_api",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(p)
    db_session.commit()
    return p


@pytest.fixture
def ai_endpoint(db_session: Session, ai_project: Project) -> Endpoint:
    """Create an endpoint for AI test case generation."""
    ep = Endpoint(
        project_id=ai_project.id,
        method="POST",
        path="/api/items",
        summary="Create an item",
        request_schema={
            "type": "object",
            "properties": {"name": {"type": "string"}},
        },
        response_schema={
            "type": "object",
            "properties": {"id": {"type": "integer"}, "name": {"type": "string"}},
        },
        enabled=True,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(ep)
    db_session.commit()
    return ep


# ── generate test cases ─────────────────────────────────────────────────────


def test_generate_test_cases(
    client: TestClient,
    ai_project: Project,
    ai_endpoint: Endpoint,
):
    """AI should generate pending_review test cases."""
    response = client.post(
        "/api/ai/generate-test-cases",
        json={
            "project_id": ai_project.id,
            "endpoint_id": ai_endpoint.id,
            "count": 3,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["case_count"] == 3
    assert data["ai_record_id"] is not None

    # Verify generated cases are pending_review
    cases_response = client.get(f"/api/projects/{ai_project.id}/test-cases?source=ai_generated")
    assert cases_response.status_code == 200
    cases = cases_response.json()["items"]
    assert len(cases) >= 3
    for case in cases:
        assert case["source"] == "ai_generated"
        assert case["status"] == "pending_review"


def test_generate_cases_project_not_found(client: TestClient):
    """Non-existent project returns 404."""
    response = client.post(
        "/api/ai/generate-test-cases",
        json={"project_id": 9999, "endpoint_id": 1, "count": 2},
    )
    assert response.status_code == 404


def test_generate_cases_endpoint_wrong_project(
    client: TestClient,
    ai_project: Project,
    ai_endpoint: Endpoint,
):
    """Incorrect project-endpoint mapping returns 404."""
    response = client.post(
        "/api/ai/generate-test-cases",
        json={
            "project_id": ai_project.id,
            "endpoint_id": 9999,
            "count": 1,
        },
    )
    assert response.status_code == 404


# ── summarize failure ───────────────────────────────────────────────────────


@pytest.fixture
def ai_test_result(db_session: Session, ai_project: Project) -> TestResult:
    """Create a test result for failure summarization."""
    run = TestRun(
        project_id=ai_project.id,
        name="ai test run",
        status="failed",
        created_at=datetime.now(UTC),
    )
    db_session.add(run)
    db_session.commit()

    tr = TestResult(
        test_run_id=run.id,
        test_case_id=None,
        status="failed",
        response_status_code=500,
        response_headers={"content-type": "application/json"},
        response_body_truncated='{"error": "Internal Server Error"}',
        response_time_ms=1500.0,
        assertion_results=[
            {
                "type": "status_code",
                "passed": False,
                "operator": "eq",
                "expected": 200,
                "actual": 500,
            }
        ],
        error_message=None,
        started_at=datetime.now(UTC),
        finished_at=datetime.now(UTC),
    )
    db_session.add(tr)
    db_session.commit()
    return tr


def test_summarize_failure(
    client: TestClient,
    ai_test_result: TestResult,
):
    """AI should summarize a test failure."""
    response = client.post(
        "/api/ai/summarize-failure",
        json={"test_result_id": ai_test_result.id},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["ai_record_id"] is not None
    assert "phenomenon" in data
    assert len(data["possible_causes"]) > 0
    assert len(data["suggested_checks"]) > 0
    # 500 error → system issue
    assert data["system_issue_possible"] is True


def test_summarize_result_not_found(client: TestClient):
    """Non-existent result returns 404."""
    response = client.post(
        "/api/ai/summarize-failure",
        json={"test_result_id": 9999},
    )
    assert response.status_code == 404


# ── list AI records ─────────────────────────────────────────────────────────


def test_list_ai_records(
    client: TestClient,
    ai_project: Project,
):
    """List AI records for a project."""
    response = client.get(f"/api/projects/{ai_project.id}/ai-records")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_list_ai_records_project_not_found(client: TestClient):
    """Non-existent project returns 404."""
    response = client.get("/api/projects/9999/ai-records")
    assert response.status_code == 404


# ── review AI record ────────────────────────────────────────────────────────


def test_review_ai_record_accept(
    client: TestClient,
    db_session: Session,
    ai_project: Project,
):
    """Accept an AI record."""
    record = AiRecord(
        project_id=ai_project.id,
        task_type="generate_test_cases",
        input_context={},
        review_status="pending_review",
        created_at=datetime.now(UTC),
    )
    db_session.add(record)
    db_session.commit()

    response = client.post(
        f"/api/ai-records/{record.id}/review",
        json={"action": "accept"},
    )
    assert response.status_code == 200
    assert response.json()["review_status"] == "accepted"


def test_review_ai_record_reject(
    client: TestClient,
    db_session: Session,
    ai_project: Project,
):
    """Reject an AI record."""
    record = AiRecord(
        project_id=ai_project.id,
        task_type="generate_test_cases",
        input_context={},
        review_status="pending_review",
        created_at=datetime.now(UTC),
    )
    db_session.add(record)
    db_session.commit()

    response = client.post(
        f"/api/ai-records/{record.id}/review",
        json={"action": "reject"},
    )
    assert response.status_code == 200
    assert response.json()["review_status"] == "rejected"


def test_review_record_not_found(client: TestClient):
    """Non-existent record returns 404."""
    response = client.post(
        "/api/ai-records/9999/review",
        json={"action": "accept"},
    )
    assert response.status_code == 404
