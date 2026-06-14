from fastapi.testclient import TestClient


def create_project(client: TestClient) -> int:
    response = client.post("/api/projects", json={"name": "Suite Project"})
    assert response.status_code == 201
    return int(response.json()["id"])


def create_test_case(client: TestClient, project_id: int, name: str) -> int:
    response = client.post(
        f"/api/projects/{project_id}/test-cases",
        json={
            "name": name,
            "steps": [{"step_order": 1, "name": "Health", "method": "GET", "path": "/health"}],
        },
    )
    assert response.status_code == 201
    return int(response.json()["id"])


def test_test_suite_crud_add_and_reorder_cases(client: TestClient) -> None:
    project_id = create_project(client)
    first_case_id = create_test_case(client, project_id, "First case")
    second_case_id = create_test_case(client, project_id, "Second case")

    create_response = client.post(
        f"/api/projects/{project_id}/test-suites",
        json={
            "name": "Smoke suite",
            "tags": ["smoke"],
            "suite_variables": {"base_path": "/api"},
        },
    )
    assert create_response.status_code == 201
    suite = create_response.json()
    assert suite["name"] == "Smoke suite"

    add_first_response = client.post(
        f"/api/test-suites/{suite['id']}/cases",
        json={"test_case_id": first_case_id},
    )
    assert add_first_response.status_code == 200
    assert add_first_response.json()["case_links"][0]["execution_order"] == 1

    add_second_response = client.post(
        f"/api/test-suites/{suite['id']}/cases",
        json={"test_case_id": second_case_id, "execution_order": 2},
    )
    assert add_second_response.status_code == 200
    assert len(add_second_response.json()["case_links"]) == 2

    reorder_response = client.put(
        f"/api/test-suites/{suite['id']}/cases/reorder",
        json=[
            {"test_case_id": first_case_id, "execution_order": 2, "enabled": False},
            {"test_case_id": second_case_id, "execution_order": 1},
        ],
    )
    assert reorder_response.status_code == 200
    links = reorder_response.json()["case_links"]
    assert [(link["test_case_id"], link["execution_order"]) for link in links] == [
        (second_case_id, 1),
        (first_case_id, 2),
    ]
    assert links[1]["enabled"] is False

    update_response = client.put(
        f"/api/test-suites/{suite['id']}",
        json={"name": "Updated smoke suite", "source": "imported"},
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Updated smoke suite"

    list_response = client.get(f"/api/projects/{project_id}/test-suites")
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    delete_response = client.delete(f"/api/test-suites/{suite['id']}")
    assert delete_response.status_code == 204


def test_suite_rejects_case_from_other_project(client: TestClient) -> None:
    first_project_id = create_project(client)
    second_response = client.post("/api/projects", json={"name": "Other Suite Project"})
    assert second_response.status_code == 201
    second_project_id = int(second_response.json()["id"])
    other_case_id = create_test_case(client, second_project_id, "Other case")

    suite_response = client.post(
        f"/api/projects/{first_project_id}/test-suites",
        json={"name": "Invalid suite"},
    )
    assert suite_response.status_code == 201

    response = client.post(
        f"/api/test-suites/{suite_response.json()['id']}/cases",
        json={"test_case_id": other_case_id},
    )

    assert response.status_code == 400
