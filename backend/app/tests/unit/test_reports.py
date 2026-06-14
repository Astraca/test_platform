"""Unit tests for Report API."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Project, TestRun


@pytest.fixture
def rpt_project(db_session: Session) -> Project:
    p = Project(
        name="report-project",
        project_type="generic_api",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(p)
    db_session.commit()
    return p


@pytest.fixture
def rpt_run(db_session: Session, rpt_project: Project) -> TestRun:
    run = TestRun(
        project_id=rpt_project.id,
        name="reportable run",
        status="passed",
        total_count=2,
        passed_count=2,
        started_at=datetime.now(UTC),
        finished_at=datetime.now(UTC),
        created_at=datetime.now(UTC),
    )
    db_session.add(run)
    db_session.commit()
    return run


def test_create_run_report(client: TestClient, rpt_run: TestRun):
    resp = client.post(
        f"/api/test-runs/{rpt_run.id}/reports",
        json={"report_type": "test_run"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["report_type"] == "test_run"
    assert "content" in data


def test_create_report_run_not_found(client: TestClient):
    resp = client.post(
        "/api/test-runs/9999/reports",
        json={"report_type": "test_run"},
    )
    assert resp.status_code == 404


def test_get_report(client: TestClient, rpt_run: TestRun):
    created = client.post(
        f"/api/test-runs/{rpt_run.id}/reports",
        json={"report_type": "test_run"},
    )
    rid = created.json()["id"]
    resp = client.get(f"/api/reports/{rid}")
    assert resp.status_code == 200
    assert resp.json()["id"] == rid


def test_get_report_not_found(client: TestClient):
    resp = client.get("/api/reports/9999")
    assert resp.status_code == 404


def test_download_report(client: TestClient, rpt_run: TestRun):
    created = client.post(
        f"/api/test-runs/{rpt_run.id}/reports",
        json={"report_type": "test_run"},
    )
    rid = created.json()["id"]
    resp = client.get(f"/api/reports/{rid}/download")
    assert resp.status_code == 200
    assert len(resp.text) > 0
