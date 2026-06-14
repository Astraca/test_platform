"""Unit tests for Code Scan API."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import CodeScanRun, Project


@pytest.fixture
def scan_project(db_session: Session) -> Project:
    """Create a project for scan testing."""
    p = Project(
        name="scan-project",
        project_type="generic_api",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(p)
    db_session.commit()
    return p


# ── create scan ─────────────────────────────────────────────────────────────


def test_create_scan_ruff(
    client: TestClient,
    scan_project: Project,
):
    """Create a ruff scan and get results."""
    payload = {"scan_type": "ruff"}
    response = client.post(
        f"/api/projects/{scan_project.id}/code-scans", json=payload
    )
    assert response.status_code == 201
    data = response.json()
    assert data["scan_type"] == "ruff"
    assert data["status"] in ("completed", "failed")
    assert data["command"] == "uv run ruff check ."


def test_create_scan_project_not_found(client: TestClient):
    """Non-existent project returns 404."""
    response = client.post(
        "/api/projects/9999/code-scans", json={"scan_type": "ruff"}
    )
    assert response.status_code == 404


def test_create_scan_invalid_type(client: TestClient, scan_project: Project):
    """Custom scan type without command is rejected in MVP."""
    response = client.post(
        f"/api/projects/{scan_project.id}/code-scans",
        json={"scan_type": "custom"},
    )
    assert response.status_code == 400


# ── list scans ──────────────────────────────────────────────────────────────


def test_list_scans(
    client: TestClient,
    scan_project: Project,
    db_session: Session,
):
    """List scans for a project."""
    scan = CodeScanRun(
        project_id=scan_project.id,
        scan_type="ruff",
        command="uv run ruff check .",
        status="completed",
        stdout="All checks passed!",
        started_at=datetime.now(UTC),
        finished_at=datetime.now(UTC),
    )
    db_session.add(scan)
    db_session.commit()

    response = client.get(f"/api/projects/{scan_project.id}/code-scans")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert data[0]["scan_type"] == "ruff"


def test_list_scans_project_not_found(client: TestClient):
    """Non-existent project returns 404."""
    response = client.get("/api/projects/9999/code-scans")
    assert response.status_code == 404


# ── get scan ────────────────────────────────────────────────────────────────


def test_get_scan(client: TestClient, db_session: Session, scan_project: Project):
    """Get a scan by id."""
    scan = CodeScanRun(
        project_id=scan_project.id,
        scan_type="pytest",
        command="uv run pytest",
        status="completed",
        stdout="10 passed",
        issue_count=0,
        started_at=datetime.now(UTC),
        finished_at=datetime.now(UTC),
    )
    db_session.add(scan)
    db_session.commit()

    response = client.get(f"/api/code-scans/{scan.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == scan.id
    assert data["scan_type"] == "pytest"
    assert data["command"] == "uv run pytest"


def test_get_scan_not_found(client: TestClient):
    """Non-existent scan returns 404."""
    response = client.get("/api/code-scans/9999")
    assert response.status_code == 404
