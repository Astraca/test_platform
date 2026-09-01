"""Unit tests for TestPack API."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Project


@pytest.fixture
def tp_project(db_session: Session) -> Project:
    """Create a project for test pack testing."""
    p = Project(
        name="tp-project",
        project_type="research_analysis",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db_session.add(p)
    db_session.commit()
    return p


# ── list available packs ────────────────────────────────────────────────────


def test_list_available_packs(client: TestClient):
    """List available test packs on disk."""
    response = client.get("/api/testpacks")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    names = [p["name"] for p in data]
    assert "research_analysis" in names
    assert "demo_sut" in names


# ── import pack ─────────────────────────────────────────────────────────────


def test_import_pack(client: TestClient):
    """Import a test pack from disk."""
    response = client.post("/api/testpacks/import", json={"pack_name": "demo_sut"})
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "demo_sut"
    assert data["version"] == "0.1.0"


def test_import_pack_not_found(client: TestClient):
    """Non-existent pack returns 404."""
    response = client.post("/api/testpacks/import", json={"pack_name": "nonexistent"})
    assert response.status_code == 404


def test_list_imported(client: TestClient):
    """List already imported test packs."""
    # Import one first
    client.post("/api/testpacks/import", json={"pack_name": "demo_sut"})
    response = client.get("/api/testpacks/imported")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1


def test_delete_imported_pack_removes_only_registry_record(client: TestClient):
    """Removing an import lets the same disk pack be imported again."""
    imported = client.post("/api/testpacks/import", json={"pack_name": "demo_sut"})
    assert imported.status_code == 200

    deleted = client.delete(f"/api/testpacks/{imported.json()['id']}")
    assert deleted.status_code == 204

    listed = client.get("/api/testpacks/imported")
    assert listed.status_code == 200
    assert all(pack["name"] != "demo_sut" for pack in listed.json())

    reimported = client.post("/api/testpacks/import", json={"pack_name": "demo_sut"})
    assert reimported.status_code == 200


def test_delete_unknown_imported_pack_returns_not_found(client: TestClient):
    """Deleting a missing imported record returns 404."""
    response = client.delete("/api/testpacks/9999")
    assert response.status_code == 404


# ── apply pack to project ───────────────────────────────────────────────────


def test_apply_pack(client: TestClient, tp_project: Project):
    """Apply a test pack to a project."""
    # Import first
    client.post("/api/testpacks/import", json={"pack_name": "demo_sut"})

    response = client.post(
        f"/api/projects/{tp_project.id}/testpacks/apply",
        json={"pack_name": "demo_sut"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["cases"] >= 1
    assert data["suites"] >= 1


def test_apply_pack_project_not_found(client: TestClient):
    """Non-existent project returns 404."""
    response = client.post(
        "/api/projects/9999/testpacks/apply",
        json={"pack_name": "demo_sut"},
    )
    assert response.status_code == 404


def test_apply_pack_not_found(client: TestClient, tp_project: Project):
    """Non-existent pack returns 404."""
    response = client.post(
        f"/api/projects/{tp_project.id}/testpacks/apply",
        json={"pack_name": "nonexistent"},
    )
    assert response.status_code == 404


# ── research_analysis pack ─────────────────────────────────────────────────


def test_apply_research_analysis_pack(client: TestClient, tp_project: Project):
    """Apply the research_analysis test pack."""
    client.post("/api/testpacks/import", json={"pack_name": "research_analysis"})

    response = client.post(
        f"/api/projects/{tp_project.id}/testpacks/apply",
        json={"pack_name": "research_analysis"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["cases"] >= 2  # upload_dataset + train_model
    assert data["suites"] >= 1  # smoke_suite

    # Verify cases were created with testpack source and approved status
    cases_response = client.get(f"/api/projects/{tp_project.id}/test-cases?source=testpack")
    assert cases_response.status_code == 200
    cases = cases_response.json()["items"]
    assert len(cases) >= 2
    for case in cases:
        assert case["source"] == "testpack"
        assert case["status"] == "approved"
        assert "research_analysis" in case["tags"]
