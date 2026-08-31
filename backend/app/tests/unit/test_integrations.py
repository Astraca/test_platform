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
