import json

from fastapi.testclient import TestClient


def create_project(client: TestClient) -> int:
    response = client.post("/api/projects", json={"name": "OpenAPI Project"})
    assert response.status_code == 201
    return int(response.json()["id"])


def test_import_openapi_json_creates_api_spec_and_endpoints(client: TestClient) -> None:
    project_id = create_project(client)
    raw_content = json.dumps(
        {
            "openapi": "3.0.3",
            "info": {"title": "Demo API", "version": "1.2.3"},
            "security": [{"bearerAuth": []}],
            "paths": {
                "/items": {
                    "get": {
                        "summary": "List items",
                        "tags": ["items"],
                        "parameters": [
                            {"name": "page", "in": "query", "schema": {"type": "integer"}}
                        ],
                        "responses": {"200": {"description": "OK"}},
                    },
                    "post": {
                        "summary": "Create item",
                        "tags": ["items", "write"],
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {"name": {"type": "string"}},
                                    }
                                }
                            }
                        },
                        "responses": {"201": {"description": "Created"}},
                    },
                }
            },
        }
    )

    import_response = client.post(
        f"/api/projects/{project_id}/api-specs/import",
        json={"name": "Demo API", "spec_type": "openapi_json", "raw_content": raw_content},
    )

    assert import_response.status_code == 201
    import_result = import_response.json()
    assert import_result["endpoint_count"] == 2
    assert import_result["api_spec"]["version"] == "1.2.3"
    assert len(import_result["api_spec"]["content_hash"]) == 64

    endpoints_response = client.get(f"/api/projects/{project_id}/endpoints?method=GET")
    assert endpoints_response.status_code == 200
    endpoints = endpoints_response.json()
    assert len(endpoints) == 1
    assert endpoints[0]["method"] == "GET"
    assert endpoints[0]["path"] == "/items"
    assert endpoints[0]["request_schema"]["parameters"]["query"]["page"]["name"] == "page"
    assert endpoints[0]["response_schema"]["status_code"] == "200"
    assert endpoints[0]["response_schema"]["content_type"] is None
    assert endpoints[0]["response_schema"]["body"] is None
    assert endpoints[0]["auth_required"] is True


def test_import_openapi_yaml_and_filter_by_tag(client: TestClient) -> None:
    project_id = create_project(client)
    raw_content = """
openapi: 3.0.3
info:
  title: YAML API
  version: 0.1.0
paths:
  /health:
    get:
      summary: Health
      tags:
        - system
      security: []
      responses:
        "200":
          description: OK
"""

    import_response = client.post(
        f"/api/projects/{project_id}/api-specs/import",
        json={"name": "YAML API", "spec_type": "openapi_yaml", "raw_content": raw_content},
    )
    assert import_response.status_code == 201

    endpoints_response = client.get(f"/api/projects/{project_id}/endpoints?tag=system")
    assert endpoints_response.status_code == 200
    endpoints = endpoints_response.json()
    assert len(endpoints) == 1
    assert endpoints[0]["path"] == "/health"
    assert endpoints[0]["auth_required"] is False


def test_import_invalid_openapi_returns_bad_request(client: TestClient) -> None:
    project_id = create_project(client)

    response = client.post(
        f"/api/projects/{project_id}/api-specs/import",
        json={"name": "Broken", "spec_type": "openapi_json", "raw_content": "{}"},
    )

    assert response.status_code == 400


def test_manual_endpoint_crud_flow(client: TestClient) -> None:
    project_id = create_project(client)

    create_response = client.post(
        f"/api/projects/{project_id}/endpoints/manual",
        json={
            "method": "POST",
            "path": "/manual",
            "summary": "Manual endpoint",
            "tags": ["manual"],
            "request_schema": {"requestBody": {"required": True}},
            "response_schema": {"200": {"description": "OK"}},
            "auth_required": False,
        },
    )
    assert create_response.status_code == 201
    endpoint = create_response.json()
    assert endpoint["api_spec_id"] is None

    update_response = client.put(
        f"/api/endpoints/{endpoint['id']}",
        json={"enabled": False, "summary": "Disabled manual endpoint"},
    )
    assert update_response.status_code == 200
    assert update_response.json()["enabled"] is False
    assert update_response.json()["summary"] == "Disabled manual endpoint"

    list_response = client.get(f"/api/projects/{project_id}/endpoints?enabled=false")
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1


def test_update_endpoint_schema(client: TestClient) -> None:
    """PUT /api/endpoints/{id} should update request_schema and response_schema."""
    # create project + endpoint
    client.post("/api/projects", json={"name": "schema-test", "project_type": "generic_api"})
    eps = client.get("/api/projects/1/endpoints")
    if eps.status_code != 200 or len(eps.json()) == 0:
        import_response = client.post(
            "/api/projects/1/api-specs/import",
            json={
                "name": "test spec",
                "spec_type": "openapi_json",
                "raw_content": json.dumps(
                    {
                        "openapi": "3.0.0",
                        "info": {"title": "T", "version": "1"},
                        "paths": {
                            "/api/test": {
                                "get": {"responses": {"200": {"description": "ok"}}}
                            }
                        },
                    }
                ),
            },
        )
        assert import_response.status_code == 201
        eps = client.get("/api/projects/1/endpoints")

    ep_list = eps.json()
    assert len(ep_list) > 0
    ep_id = ep_list[0]["id"]

    # update schema
    new_req = {
        "type": "object",
        "required": ["name"],
        "properties": {"name": {"type": "string", "description": "user name", "example": "Alice"}},
    }
    new_resp = {"type": "object", "properties": {"success": {"type": "boolean"}}}
    resp = client.put(
        f"/api/endpoints/{ep_id}",
        json={"request_schema": new_req, "response_schema": new_resp},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["request_schema"] == new_req
    assert data["response_schema"] == new_resp
    assert data["request_schema"]["required"] == ["name"]
    assert data["response_schema"]["properties"]["success"]["type"] == "boolean"
