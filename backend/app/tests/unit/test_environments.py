from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.environment import Environment


def create_project(client: TestClient) -> int:
    response = client.post("/api/projects", json={"name": "Env Project"})
    assert response.status_code == 201
    return int(response.json()["id"])


def test_environment_crud_and_default_switch(client: TestClient, db_session: Session) -> None:
    project_id = create_project(client)

    first_response = client.post(
        f"/api/projects/{project_id}/environments",
        json={
            "name": "Dev",
            "base_url": "https://dev.example.com",
            "auth_type": "bearer_token",
            "auth_config": {"Authorization": "Bearer abcdefghijklmnop"},
            "request_timeout_seconds": 15,
            "variables": {"tenant": "test", "api_version": "v1"},
        },
    )
    assert first_response.status_code == 201
    first_environment = first_response.json()
    assert first_environment["is_default"] is True
    assert first_environment["auth_config_masked"]["Authorization"] == "Bear****mnop"
    stored_environment = db_session.get(Environment, first_environment["id"])
    assert stored_environment is not None
    assert stored_environment.auth_config_encrypted["Authorization"] == "Bear****mnop"
    assert first_environment["variables"] == {"tenant": "test", "api_version": "v1"}

    second_response = client.post(
        f"/api/projects/{project_id}/environments",
        json={
            "name": "Staging",
            "base_url": "https://staging.example.com",
            "auth_type": "api_key_header",
            "auth_config": {"api_key": "secret"},
            "is_default": True,
        },
    )
    assert second_response.status_code == 201
    second_environment = second_response.json()
    assert second_environment["is_default"] is True
    assert second_environment["auth_config_masked"]["api_key"] == "se****"

    list_response = client.get(f"/api/projects/{project_id}/environments")
    assert list_response.status_code == 200
    environments = list_response.json()
    assert [environment["name"] for environment in environments] == ["Dev", "Staging"]
    assert environments[0]["is_default"] is False
    assert environments[1]["is_default"] is True

    set_default_response = client.post(f"/api/environments/{first_environment['id']}/set-default")
    assert set_default_response.status_code == 200
    assert set_default_response.json()["is_default"] is True

    update_response = client.put(
        f"/api/environments/{first_environment['id']}",
        json={"name": "Development", "request_timeout_seconds": 20},
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Development"
    assert update_response.json()["request_timeout_seconds"] == 20

    delete_response = client.delete(f"/api/environments/{second_environment['id']}")
    assert delete_response.status_code == 200


def test_environment_requires_existing_project(client: TestClient) -> None:
    response = client.post(
        "/api/projects/999/environments",
        json={"name": "Missing", "base_url": "https://missing.example.com"},
    )

    assert response.status_code == 404
