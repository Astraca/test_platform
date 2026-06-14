"""Unified OpenAPI parser — extracts standardized request/response schemas from JSON/YAML.

Produces consistent structures for both preview and import, regardless of input format.
"""

from __future__ import annotations

import json
from typing import Any

import yaml

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}
CONTENT_TYPE_PRIORITY = [
    "application/json",
    "multipart/form-data",
    "application/x-www-form-urlencoded",
]
STATUS_PRIORITY = ["200", "201", "default"]


class OpenApiParseError(ValueError):
    """Raised when an OpenAPI document cannot be parsed."""


# ── entry points ────────────────────────────────────────────────────────────


def parse_document(raw: str, spec_type: str) -> dict[str, Any]:
    """Parse raw JSON or YAML into a dict, with validation."""
    if spec_type not in ("openapi_json", "openapi_yaml"):
        raise OpenApiParseError(f"Unsupported spec type: {spec_type}")
    try:
        doc = json.loads(raw) if spec_type == "openapi_json" else yaml.safe_load(raw)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise OpenApiParseError("文档内容不是有效的 JSON 或 YAML") from exc
    if not isinstance(doc, dict):
        raise OpenApiParseError("文档根节点必须是 JSON Object")
    if "openapi" not in doc:
        raise OpenApiParseError("缺少 openapi 字段")
    if not isinstance(doc.get("info"), dict):
        raise OpenApiParseError("缺少 info 字段")
    if not isinstance(doc.get("paths"), dict):
        raise OpenApiParseError("缺少 paths 字段或格式不正确")
    return doc


def extract_endpoints(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract all endpoint descriptors from a parsed OpenAPI document."""
    paths = doc["paths"]
    root_security = doc.get("security")
    endpoints: list[dict[str, Any]] = []

    for path, path_item in paths.items():
        if not isinstance(path, str) or not isinstance(path_item, dict):
            continue
        path_params = path_item.get("parameters") or []
        for method, operation in path_item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            ep = _build_endpoint(method.upper(), path, operation, path_params, root_security)
            endpoints.append(ep)
    return endpoints


def get_doc_title(doc: dict[str, Any]) -> str:
    """Read document title."""
    return str(doc.get("info", {}).get("title", "Untitled"))


def get_doc_version(doc: dict[str, Any]) -> str | None:
    """Read document version."""
    v = doc.get("info", {}).get("version")
    return str(v) if v else None


# ── endpoint builder ────────────────────────────────────────────────────────


def _build_endpoint(
    method: str,
    path: str,
    operation: dict[str, Any],
    path_params: list[Any],
    root_security: Any,
) -> dict[str, Any]:
    return {
        "method": method,
        "path": path,
        "tags": _read_tags(operation),
        "summary": operation.get("summary"),
        "description": operation.get("description"),
        "operation_id": operation.get("operationId"),
        "request_schema": _build_request_schema(operation, path_params),
        "response_schema": _build_response_schema(operation.get("responses")),
        "auth_required": _operation_requires_auth(operation, root_security),
        "raw_operation": operation,
    }


# ── request schema ──────────────────────────────────────────────────────────


def _build_request_schema(operation: dict[str, Any], path_params: list[Any]) -> dict[str, Any]:
    """Build standardized request_schema."""
    # Merge parameters (operation-level overrides path-level)
    params_map: dict[str, dict[str, Any]] = {}
    for p in _normalize_params(path_params):
        params_map.setdefault(p["in"], {})[p["name"]] = p
    for p in _normalize_params(operation.get("parameters") or []):
        params_map.setdefault(p["in"], {})[p["name"]] = p

    parameters: dict[str, dict[str, Any]] = {}
    for loc in ("path", "query", "header", "cookie"):
        if loc in params_map:
            parameters[loc] = params_map[loc]

    # Extract request body
    request_body = operation.get("requestBody")
    content_type, body = _extract_content(request_body)

    return {
        "content_type": content_type,
        "body": body,
        "parameters": parameters,
    }


# ── response schema ─────────────────────────────────────────────────────────


def _build_response_schema(responses: Any) -> dict[str, Any]:
    """Build standardized response_schema."""
    if not isinstance(responses, dict) or not responses:
        return {"status_code": "200", "content_type": None, "body": None}

    # Find best status code
    chosen_code: str | None = None
    for code in STATUS_PRIORITY:
        if code in responses:
            chosen_code = code
            break
    if chosen_code is None:
        # Pick first response that has a content schema
        for code, resp in responses.items():
            if isinstance(resp, dict) and resp.get("content"):
                chosen_code = code
                break
    if chosen_code is None:
        chosen_code = next(iter(responses.keys()), "200")

    chosen_resp = responses.get(chosen_code, {}) if isinstance(responses, dict) else {}
    chosen_content = (
        chosen_resp.get("content") if isinstance(chosen_resp, dict) else None
    )
    content_type, body = _extract_content(chosen_content)

    return {"status_code": chosen_code, "content_type": content_type, "body": body}


# ── content extraction ──────────────────────────────────────────────────────


def _extract_content(container: Any) -> tuple[str | None, dict[str, Any] | None]:
    """Extract (content_type, body_schema) from a requestBody or response content dict."""
    if not isinstance(container, dict):
        content = None
    else:
        # requestBody may have content directly or be the content wrapper
        content = container.get("content") if "content" in container else container

    if not isinstance(content, dict):
        return None, None

    # Pick best content type
    for ct in CONTENT_TYPE_PRIORITY:
        if ct in content:
            media = content[ct]
            if isinstance(media, dict):
                schema = media.get("schema")
                if isinstance(schema, dict):
                    return ct, schema
                return ct, None

    # Fallback: first available
    first_ct = next(iter(content.keys()), None)
    if first_ct:
        media = content[first_ct]
        if isinstance(media, dict):
            schema = media.get("schema")
            return first_ct, schema if isinstance(schema, dict) else None
        return first_ct, None

    return None, None


# ── parameter normalization ─────────────────────────────────────────────────


def _normalize_params(raw: Any) -> list[dict[str, Any]]:
    """Normalize parameters list — keep only recognized 'in' locations and preserve schema."""
    if not isinstance(raw, list):
        return []
    result: list[dict[str, Any]] = []
    for p in raw:
        if not isinstance(p, dict):
            continue
        loc = p.get("in")
        if loc not in ("path", "query", "header", "cookie"):
            continue
        name = p.get("name")
        if not isinstance(name, str):
            continue
        entry: dict[str, Any] = {"name": name, "in": loc}
        if "required" in p:
            entry["required"] = bool(p["required"])
        if "description" in p:
            entry["description"] = str(p["description"])
        if "schema" in p and isinstance(p["schema"], dict):
            entry["schema"] = p["schema"]
        if "example" in p:
            entry["example"] = p["example"]
        result.append(entry)
    return result


# ── helpers ─────────────────────────────────────────────────────────────────


def _read_tags(operation: dict[str, Any]) -> list[str]:
    tags = operation.get("tags")
    if isinstance(tags, list):
        return [t for t in tags if isinstance(t, str)]
    return []


def _operation_requires_auth(operation: dict[str, Any], root_security: Any) -> bool:
    if "security" in operation:
        sec = operation["security"]
        return isinstance(sec, list) and len(sec) > 0
    return isinstance(root_security, list) and len(root_security) > 0
