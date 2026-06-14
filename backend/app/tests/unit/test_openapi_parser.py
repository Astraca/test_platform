"""Unit tests for unified OpenAPI parser."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services.openapi_parser_service import (
    OpenApiParseError,
    extract_endpoints,
    parse_document,
)

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent.parent / "assets" / "openapi_templates"


def _load(name: str) -> str:
    return (ASSETS / name).read_text(encoding="utf-8")


# ── parse document ──────────────────────────────────────────────────────────


def test_parse_json_template():
    doc = parse_document(_load("openapi_template_research_analysis.json"), "openapi_json")
    assert doc["openapi"] == "3.0.3"
    assert doc["info"]["title"] == "Research Analysis System API"


def test_parse_yaml_template():
    doc = parse_document(_load("openapi_template_research_analysis.yaml"), "openapi_yaml")
    assert doc["openapi"] == "3.0.3"
    assert doc["info"]["title"] == "Research Analysis System API"


def test_json_yaml_endpoint_count_equal():
    doc_json = parse_document(_load("openapi_template_research_analysis.json"), "openapi_json")
    doc_yaml = parse_document(_load("openapi_template_research_analysis.yaml"), "openapi_yaml")
    assert len(extract_endpoints(doc_json)) == len(extract_endpoints(doc_yaml)) == 4


# ── validation ──────────────────────────────────────────────────────────────


def test_missing_openapi_raises():
    with pytest.raises(OpenApiParseError, match="openapi"):
        parse_document('{"info":{},"paths":{}}', "openapi_json")


def test_missing_info_raises():
    with pytest.raises(OpenApiParseError, match="info"):
        parse_document('{"openapi":"3.0","paths":{}}', "openapi_json")


def test_missing_paths_raises():
    with pytest.raises(OpenApiParseError, match="paths"):
        parse_document('{"openapi":"3.0","info":{}}', "openapi_json")


def test_invalid_json_raises():
    with pytest.raises(OpenApiParseError, match="JSON"):
        parse_document("not json", "openapi_json")


# ── /api/auth/login ─────────────────────────────────────────────────────────


def test_login_request_body_properties():
    doc = parse_document(_load("openapi_template_research_analysis.json"), "openapi_json")
    endpoints = {ep["path"]: ep for ep in extract_endpoints(doc)}
    login = endpoints["/api/auth/login"]
    req = login["request_schema"]
    assert req["content_type"] == "application/json"
    assert req["body"]["properties"]["username"]["type"] == "string"
    assert req["body"]["properties"]["password"]["type"] == "string"
    assert req["body"]["required"] == ["username", "password"]


def test_login_response_schema():
    doc = parse_document(_load("openapi_template_research_analysis.json"), "openapi_json")
    endpoints = {ep["path"]: ep for ep in extract_endpoints(doc)}
    login = endpoints["/api/auth/login"]
    resp = login["response_schema"]
    assert resp["status_code"] == "200"
    assert resp["content_type"] == "application/json"
    props = resp["body"]["properties"]
    assert "success" in props
    assert "data" in props
    assert props["data"]["properties"]["access_token"]["type"] == "string"


# ── /api/datasets (GET) ─────────────────────────────────────────────────────


def test_datasets_get_query_params():
    doc = parse_document(_load("openapi_template_research_analysis.json"), "openapi_json")
    endpoints = {ep["path"]: ep for ep in extract_endpoints(doc)}
    ds = endpoints["/api/datasets"]
    req = ds["request_schema"]
    assert req["content_type"] is None  # GET has no body
    assert req["body"] is None
    assert "query" in req["parameters"]
    assert "page" in req["parameters"]["query"]
    assert "page_size" in req["parameters"]["query"]


# ── /api/datasets/upload ────────────────────────────────────────────────────


def test_upload_multipart():
    doc = parse_document(_load("openapi_template_research_analysis.json"), "openapi_json")
    endpoints = {ep["path"]: ep for ep in extract_endpoints(doc)}
    upload = endpoints["/api/datasets/upload"]
    req = upload["request_schema"]
    assert req["content_type"] == "multipart/form-data"
    assert "file" in req["body"]["properties"]


# ── /api/training/jobs/{job_id} ─────────────────────────────────────────────


def test_training_job_path_param():
    doc = parse_document(_load("openapi_template_research_analysis.json"), "openapi_json")
    endpoints = {ep["path"]: ep for ep in extract_endpoints(doc)}
    job = endpoints["/api/training/jobs/{job_id}"]
    req = job["request_schema"]
    assert "path" in req["parameters"]
    assert "job_id" in req["parameters"]["path"]
    assert req["parameters"]["path"]["job_id"]["required"] is True


# ── preview API ─────────────────────────────────────────────────────────────


def test_preview_api(client: TestClient):
    """POST /api/projects/{id}/api-specs/preview returns parsed preview."""
    # create project first
    client.post("/api/projects", json={"name": "preview-test", "project_type": "generic_api"})
    raw = _load("openapi_template_research_analysis.json")
    resp = client.post(
        "/api/projects/1/api-specs/preview",
        json={"name": "test", "spec_type": "openapi_json", "raw_content": raw},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Research Analysis System API"
    assert data["endpoint_count"] == 4
    assert len(data["endpoints"]) == 4


def test_preview_bad_spec_returns_400(client: TestClient):
    client.post("/api/projects", json={"name": "bad-spec", "project_type": "generic_api"})
    resp = client.post(
        "/api/projects/1/api-specs/preview",
        json={"name": "bad", "spec_type": "openapi_json", "raw_content": "not json"},
    )
    assert resp.status_code == 400


# ── raw_operation ───────────────────────────────────────────────────────────


def test_raw_operation_preserved():
    doc = parse_document(_load("openapi_template_research_analysis.json"), "openapi_json")
    endpoints = extract_endpoints(doc)
    login = [ep for ep in endpoints if ep["path"] == "/api/auth/login"][0]
    assert "raw_operation" in login
    assert login["raw_operation"]["operationId"] == "login"
    assert login["raw_operation"]["tags"] == ["认证"]


# ── import via API ──────────────────────────────────────────────────────────


def test_import_creates_endpoints(client: TestClient):
    client.post("/api/projects", json={"name": "import-test", "project_type": "generic_api"})
    raw = _load("openapi_template_research_analysis.json")
    resp = client.post(
        "/api/projects/1/api-specs/import",
        json={"name": "imported", "spec_type": "openapi_json", "raw_content": raw},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["endpoint_count"] == 4

    # verify endpoints are listed
    eps = client.get("/api/projects/1/endpoints")
    assert eps.status_code == 200
    assert len(eps.json()) == 4


# ── YAML import parity ──────────────────────────────────────────────────────


def test_yaml_import_parity(client: TestClient):
    """YAML import should produce same endpoint count as JSON."""
    client.post("/api/projects", json={"name": "yaml-parity", "project_type": "generic_api"})
    raw = _load("openapi_template_research_analysis.yaml")
    resp = client.post(
        "/api/projects/1/api-specs/import",
        json={"name": "yaml-import", "spec_type": "openapi_yaml", "raw_content": raw},
    )
    assert resp.status_code == 201
    assert resp.json()["endpoint_count"] == 4
