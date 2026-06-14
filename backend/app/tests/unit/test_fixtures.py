"""Unit tests for Fixture API."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Project


@pytest.fixture
def fix_project(db_session: Session) -> Project:
    p = Project(
        name="fixture-project",
        project_type="generic_api",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(p)
    db_session.commit()
    return p


def test_create_fixture(client: TestClient, fix_project: Project):
    resp = client.post(
        f"/api/projects/{fix_project.id}/fixtures",
        json={"name": "test data", "fixture_type": "json", "json_content": '{"key": "value"}'},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "test data"
    assert data["fixture_type"] == "json"
    assert data["json_content"] == '{"key": "value"}'


def test_list_fixtures(client: TestClient, fix_project: Project):
    client.post(
        f"/api/projects/{fix_project.id}/fixtures",
        json={"name": "f1", "fixture_type": "json", "json_content": "{}"},
    )
    resp = client.get(f"/api/projects/{fix_project.id}/fixtures")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


def test_get_fixture(client: TestClient, fix_project: Project):
    created = client.post(
        f"/api/projects/{fix_project.id}/fixtures",
        json={"name": "f2", "fixture_type": "csv", "json_content": "a,b,c"},
    )
    fid = created.json()["id"]
    resp = client.get(f"/api/fixtures/{fid}")
    assert resp.status_code == 200
    assert resp.json()["fixture_type"] == "csv"


def test_delete_fixture(client: TestClient, fix_project: Project):
    created = client.post(
        f"/api/projects/{fix_project.id}/fixtures",
        json={"name": "to-delete", "fixture_type": "json", "json_content": "{}"},
    )
    fid = created.json()["id"]
    resp = client.delete(f"/api/fixtures/{fid}")
    assert resp.status_code == 204

    resp2 = client.get(f"/api/fixtures/{fid}")
    assert resp2.status_code == 404


def test_fixture_not_found(client: TestClient):
    resp = client.get("/api/fixtures/9999")
    assert resp.status_code == 404


def test_create_fixture_project_not_found(client: TestClient):
    resp = client.post(
        "/api/projects/9999/fixtures",
        json={"name": "x", "fixture_type": "json", "json_content": "{}"},
    )
    assert resp.status_code == 404
