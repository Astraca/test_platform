"""Request builder — builds httpx.Request objects from TestStep + context."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.masking import mask_mapping
from app.models.environment import Environment
from app.models.test_case import TestStep
from app.runners.variable_engine import VariableContext


def build_request(
    step: TestStep,
    environment: Environment,
    variable_context: VariableContext,
) -> httpx.Request:
    """Construct an httpx request from a test step and environment.

    Variables in path, headers, query_params, and body are substituted.
    """
    # Resolve base URL
    base_url = environment.base_url.rstrip("/")
    path = variable_context.substitute(step.path)
    url = f"{base_url}{path}" if path.startswith("/") else f"{base_url}/{path}"

    # Substitute variables in headers
    headers = variable_context.substitute_mapping(dict(step.headers))

    # Add authentication headers from environment config
    auth_headers = _build_auth_headers(environment)
    # Environment auth headers take lower priority than step headers
    headers = {**auth_headers, **headers}

    # Substitute and build query params
    params = variable_context.substitute_mapping(dict(step.query_params))

    # Determine content and body
    content: bytes | None = None
    json_body: Any = None
    data: dict[str, Any] | None = None
    files: list | None = None

    if step.request_body:
        json_body = variable_context.substitute_value(dict(step.request_body))

    if step.form_data:
        data = variable_context.substitute_mapping(dict(step.form_data))

    if step.file_refs:
        # File upload — build multipart from file_refs
        files = _build_files(step.file_refs, variable_context)

    # Build the httpx request
    timeout = step.timeout_seconds or environment.request_timeout_seconds or 30

    request = httpx.Request(
        method=step.method.upper(),
        url=url,
        headers=headers,
        params=params,
        json=json_body if json_body else None,
        data=data if data else None,
        files=files if files else None,
        content=content,
    )

    # Attach timeout for later use (httpx.Request doesn't natively carry timeout)
    request.extensions = {"timeout": timeout}  # type: ignore[attr-defined]

    return request


def build_request_snapshot(step: TestStep, request: httpx.Request) -> dict[str, Any]:
    """Produce a sanitized request snapshot for recording."""
    headers = dict(request.headers)
    return {
        "method": step.method.upper(),
        "url": str(request.url),
        "headers": mask_mapping(headers),
        "query_params": dict(step.query_params),
        "body": _snapshot_body(step),
        "timeout_seconds": step.timeout_seconds,
    }


def _build_auth_headers(environment: Environment) -> dict[str, str]:
    """Build HTTP headers from environment auth configuration."""
    auth_type = environment.auth_type
    auth_config = environment.auth_config_encrypted or {}

    if auth_type == "bearer_token":
        token = auth_config.get("token", "")
        return {"Authorization": f"Bearer {token}"}
    elif auth_type == "api_key_header":
        header_name = auth_config.get("header_name", "X-API-Key")
        api_key = auth_config.get("api_key", "")
        return {header_name: api_key}
    elif auth_type == "basic_auth":
        import base64

        username = auth_config.get("username", "")
        password = auth_config.get("password", "")
        encoded = base64.b64encode(f"{username}:{password}".encode()).decode()
        return {"Authorization": f"Basic {encoded}"}
    elif auth_type == "cookie":
        cookie = auth_config.get("cookie", "")
        return {"Cookie": cookie} if cookie else {}
    return {}


def _build_files(
    file_refs: dict[str, Any], variable_context: VariableContext
) -> list[tuple[str, tuple[str, bytes]]]:
    """Build httpx file tuples from file references.

    Each file_ref entry: ``{"field_name": "file", "file_path": "fixtures/example.csv"}``
    or ``{"field_name": "file", "content": "...", "filename": "data.csv"}``.
    """
    files: list[tuple[str, tuple[str, bytes]]] = []
    for field_name, ref in file_refs.items():
        if isinstance(ref, dict):
            content = ref.get("content", "").encode("utf-8")
            filename = variable_context.substitute(ref.get("filename", field_name))
            files.append((field_name, (filename, content)))
        elif isinstance(ref, str):
            # ref is a file path — read the file
            resolved_path = variable_context.substitute(ref)
            try:
                with open(resolved_path, "rb") as f:
                    content = f.read()
                name = resolved_path.rsplit("/", 1)[-1] if "/" in resolved_path else resolved_path
                files.append((field_name, (name, content)))
            except FileNotFoundError:
                # Fixture missing — runner will handle this as an error result
                raise
            except OSError as exc:
                raise OSError(f"Cannot read fixture file: {resolved_path}") from exc
    return files


def _snapshot_body(step: TestStep) -> str | None:
    """Return a string representation of the request body for snapshots."""
    if step.request_body:
        return str(step.request_body)[:1000]
    if step.form_data:
        return str(step.form_data)[:1000]
    if step.file_refs:
        return f"<file upload: {list(step.file_refs.keys())}>"
    return None
