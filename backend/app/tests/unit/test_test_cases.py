from fastapi.testclient import TestClient


def create_project(client: TestClient) -> int:
    response = client.post("/api/projects", json={"name": "Case Project"})
    assert response.status_code == 201
    return int(response.json()["id"])


def create_endpoint(client: TestClient, project_id: int) -> int:
    response = client.post(
        f"/api/projects/{project_id}/endpoints/manual",
        json={"method": "GET", "path": "/items", "summary": "List items"},
    )
    assert response.status_code == 201
    return int(response.json()["id"])


def test_test_case_crud_review_disable_and_duplicate(client: TestClient) -> None:
    project_id = create_project(client)
    endpoint_id = create_endpoint(client, project_id)

    create_response = client.post(
        f"/api/projects/{project_id}/test-cases",
        json={
            "endpoint_id": endpoint_id,
            "name": "List items succeeds",
            "case_type": "api",
            "priority": "P1",
            "source": "ai_generated",
            "status": "approved",
            "tags": ["smoke"],
            "steps": [
                {
                    "step_order": 1,
                    "name": "List items",
                    "method": "GET",
                    "path": "/items",
                    "assertions": [{"type": "status_code", "operator": "eq", "expected": 200}],
                    "extractors": [{"name": "item_count", "source": "json", "path": "$.count"}],
                }
            ],
        },
    )
    assert create_response.status_code == 201
    test_case = create_response.json()
    assert test_case["status"] == "pending_review"
    assert test_case["steps"][0]["assertions"][0]["type"] == "status_code"

    list_response = client.get(f"/api/projects/{project_id}/test-cases?status=pending_review")
    assert list_response.status_code == 200
    assert len(list_response.json()["items"]) == 1

    update_response = client.put(
        f"/api/test-cases/{test_case['id']}",
        json={
            "name": "List items updated",
            "steps": [
                {
                    "step_order": 1,
                    "name": "List items updated",
                    "method": "GET",
                    "path": "/items",
                    "timeout_seconds": 20,
                    "assertions": [{"type": "status_code", "operator": "eq", "expected": 200}],
                }
            ],
        },
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "List items updated"
    assert update_response.json()["steps"][0]["timeout_seconds"] == 20

    approve_response = client.post(f"/api/test-cases/{test_case['id']}/approve")
    assert approve_response.status_code == 200
    assert approve_response.json()["status"] == "approved"

    disable_response = client.post(f"/api/test-cases/{test_case['id']}/disable")
    assert disable_response.status_code == 200
    assert disable_response.json()["status"] == "disabled"

    duplicate_response = client.post(f"/api/test-cases/{test_case['id']}/duplicate")
    assert duplicate_response.status_code == 200
    duplicated = duplicate_response.json()
    assert duplicated["name"] == "List items updated 副本"
    assert duplicated["status"] == "pending_review"
    assert len(duplicated["steps"]) == 1

    delete_response = client.delete(f"/api/test-cases/{test_case['id']}")
    assert delete_response.status_code == 204


def test_test_case_rejects_endpoint_from_other_project(client: TestClient) -> None:
    first_project_id = create_project(client)
    second_response = client.post("/api/projects", json={"name": "Other Project"})
    assert second_response.status_code == 201
    endpoint_id = create_endpoint(client, int(second_response.json()["id"]))

    response = client.post(
        f"/api/projects/{first_project_id}/test-cases",
        json={"endpoint_id": endpoint_id, "name": "Invalid endpoint"},
    )

    assert response.status_code == 400
