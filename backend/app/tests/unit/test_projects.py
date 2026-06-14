from fastapi.testclient import TestClient


def test_project_crud_flow(client: TestClient) -> None:
    create_response = client.post(
        "/api/projects",
        json={
            "name": "Generic API",
            "description": "A generic system under test",
            "project_type": "generic_api",
            "repo_url": "https://example.com/repo.git",
            "backend_base_url": "https://api.example.com",
            "frontend_base_url": "https://app.example.com",
        },
    )
    assert create_response.status_code == 201
    project = create_response.json()
    assert project["id"] == 1
    assert project["name"] == "Generic API"

    list_response = client.get("/api/projects")
    assert list_response.status_code == 200
    assert [item["name"] for item in list_response.json()] == ["Generic API"]

    update_response = client.put(
        f"/api/projects/{project['id']}",
        json={"name": "Generic API Updated", "description": "Updated"},
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Generic API Updated"

    overview_response = client.get(f"/api/projects/{project['id']}/overview")
    assert overview_response.status_code == 200
    overview = overview_response.json()
    assert overview["project_id"] == project["id"]
    assert "pass_rate" in overview
    assert "total_test_cases" in overview

    delete_response = client.delete(f"/api/projects/{project['id']}")
    assert delete_response.status_code == 204

    missing_response = client.get(f"/api/projects/{project['id']}")
    assert missing_response.status_code == 404


def test_project_name_must_be_unique(client: TestClient) -> None:
    payload = {"name": "Duplicate", "project_type": "generic_api"}

    first_response = client.post("/api/projects", json=payload)
    second_response = client.post("/api/projects", json=payload)

    assert first_response.status_code == 201
    assert second_response.status_code == 409
