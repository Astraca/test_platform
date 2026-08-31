"""Tests for the split runtime-config and AI-config assets."""

from fastapi.testclient import TestClient


def _project_id(client: TestClient) -> int:
    return int(client.post("/api/projects", json={"name": "Config Project"}).json()["id"])


def test_runtime_config_is_file_shaped_and_rejects_plaintext_secret(client: TestClient) -> None:
    project_id = _project_id(client)
    payload = {
        "integration_id": "appmanager",
        "name": "门户测试环境",
        "config_format": "ini",
        "content": "[portal]\nbase_url = https://portal.example.com\npassword = secret://portal-password\n",
    }
    created = client.post(f"/api/projects/{project_id}/integration-runtime-configs", json=payload)
    assert created.status_code == 201
    config = created.json()
    assert config["config_format"] == "ini"

    downloaded = client.get(f"/api/integration-runtime-configs/{config['id']}/download")
    assert downloaded.status_code == 200
    assert downloaded.text == payload["content"]

    unsafe = client.post(
        f"/api/projects/{project_id}/integration-runtime-configs",
        json={
            **payload,
            "name": "不安全配置",
            "content": "PASSWORD=not-allowed\n",
            "config_format": "dotenv",
        },
    )
    assert unsafe.status_code == 400
    assert "敏感字段" in unsafe.json()["detail"]


def test_ai_provider_config_supports_local_endpoint_and_prompt_templates(
    client: TestClient,
) -> None:
    project_id = _project_id(client)
    payload = {
        "name": "本地 vLLM",
        "provider": "openai_compatible",
        "endpoint_url": "http://127.0.0.1:8001/v1",
        "model_identifier": "test-model",
        "credential_ref": "secret://local-ai-key",
        "temperature_milli": 300,
        "system_prompt": "只输出 JSON",
        "prompt_templates": {"generate_test_cases": "生成测试草稿"},
        "is_default": True,
    }
    created = client.post(f"/api/projects/{project_id}/ai-provider-configs", json=payload)
    assert created.status_code == 201
    config = created.json()
    assert config["provider"] == "openai_compatible"
    assert config["is_default"] is True
    assert config["prompt_templates"]["generate_test_cases"] == "生成测试草稿"

    listed = client.get(f"/api/projects/{project_id}/ai-provider-configs")
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == config["id"]

    unsafe = client.post(
        f"/api/projects/{project_id}/ai-provider-configs",
        json={**payload, "name": "不安全 AI", "credential_ref": "plain-key"},
    )
    assert unsafe.status_code == 400
    assert "凭据" in unsafe.json()["detail"]
