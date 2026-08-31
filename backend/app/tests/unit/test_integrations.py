"""Integration catalog and configuration validation tests."""

from fastapi.testclient import TestClient


def test_list_integrations_contains_supported_legacy_projects(client: TestClient) -> None:
    response = client.get("/api/integrations")

    assert response.status_code == 200
    items = response.json()
    assert {item["id"] for item in items} == {"appmanager", "usermanager", "session_scripts"}
    appmanager = next(item for item in items if item["id"] == "appmanager")
    assert {action["id"] for action in appmanager["actions"]} == {"validate", "preflight", "all"}


def test_validate_integration_config_reports_required_fields(client: TestClient) -> None:
    response = client.post(
        "/api/integrations/appmanager/validate",
        json={"action": "validate", "rows": [{"appName": "Demo"}]},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert "应用 ID" in response.json()["errors"][0]


def test_validate_integration_config_accepts_valid_rows(client: TestClient) -> None:
    response = client.post(
        "/api/integrations/usermanager/validate",
        json={
            "action": "validate",
            "rows": [
                {
                    "登录账号": "demo-user",
                    "用户中文名": "演示用户",
                    "所属部门ID": 1,
                    "用户密码": "secret",
                }
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()["valid"] is True


def test_validate_integration_config_rejects_unknown_action(client: TestClient) -> None:
    response = client.post(
        "/api/integrations/session_scripts/validate",
        json={"action": "unknown", "rows": []},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert response.json()["errors"] == ["集成未声明该动作"]


def test_list_integration_templates_only_returns_shipped_examples(client: TestClient) -> None:
    response = client.get("/api/integrations/appmanager/templates")

    assert response.status_code == 200
    templates = response.json()
    assert any(item["path"] == "portal.ini.example" for item in templates)
    assert all("password" in item["content"]["sections"]["portal"] for item in templates)


def test_project_can_save_manual_integration_config(client: TestClient) -> None:
    project = client.post("/api/projects", json={"name": "Integration Project"}).json()
    payload = {
        "integration_id": "appmanager",
        "action_id": "validate",
        "name": "应用校验配置",
        "source": "manual",
        "content": {"rows": [{"appId": "demo", "appName": "Demo"}]},
    }

    create_response = client.post(
        f"/api/projects/{project['id']}/integration-configs", json=payload
    )
    assert create_response.status_code == 201
    assert create_response.json()["project_id"] == project["id"]

    list_response = client.get(f"/api/projects/{project['id']}/integration-configs")
    assert list_response.status_code == 200
    assert list_response.json()[0]["name"] == "应用校验配置"


def test_project_can_import_safe_csv_template(client: TestClient) -> None:
    project = client.post("/api/projects", json={"name": "Template Project"}).json()
    response = client.post(
        f"/api/projects/{project['id']}/integration-configs",
        json={
            "integration_id": "session_scripts",
            "action_id": "preflight",
            "name": "会话场景模板",
            "source": "template",
            "template_path": "examples/smoke.csv",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["content_format"] == "csv"
    assert body["content"]["rows"]


def test_project_config_rejects_template_path_traversal(client: TestClient) -> None:
    project = client.post("/api/projects", json={"name": "Unsafe Template Project"}).json()
    response = client.post(
        f"/api/projects/{project['id']}/integration-configs",
        json={
            "integration_id": "appmanager",
            "action_id": "validate",
            "name": "越权模板",
            "source": "template",
            "template_path": "../../backend/.env",
        },
    )

    assert response.status_code == 400


def test_project_config_rejects_plaintext_secret(client: TestClient) -> None:
    project = client.post("/api/projects", json={"name": "Secret Project"}).json()
    response = client.post(
        f"/api/projects/{project['id']}/integration-configs",
        json={
            "integration_id": "usermanager",
            "action_id": "validate",
            "name": "用户配置",
            "source": "manual",
            "content": {
                "rows": [
                    {
                        "登录账号": "demo-user",
                        "用户中文名": "演示用户",
                        "所属部门ID": 1,
                        "用户密码": "plain-text-password",
                    }
                ]
            },
        },
    )

    assert response.status_code == 400
    assert "敏感字段" in response.json()["detail"]
