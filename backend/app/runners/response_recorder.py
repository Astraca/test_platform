"""Response recorder — captures and sanitizes HTTP response data for storage."""

from __future__ import annotations

import json
from typing import Any

from app.core.config import get_settings
from app.core.masking import mask_mapping


def record_response(
    response: Any,  # httpx.Response
    response_time_ms: float,
) -> dict[str, Any]:
    """Build a structured response context from an httpx Response.

    Returns a dict with:
    - status_code
    - headers (dict)
    - body_text (str)
    - body_json (dict | None)
    - response_time_ms (float)
    """
    headers = dict(response.headers) if hasattr(response, "headers") else {}

    body_text = ""
    try:
        body_text = response.text if hasattr(response, "text") else ""
    except Exception:
        body_text = ""

    body_json: dict[str, Any] | None = None
    try:
        body_json = response.json() if body_text else None
    except (json.JSONDecodeError, Exception):
        body_json = None

    return {
        "status_code": response.status_code if hasattr(response, "status_code") else 0,
        "headers": headers,
        "body_text": body_text,
        "body_json": body_json,
        "response_time_ms": response_time_ms,
    }


def build_response_snapshot(
    status_code: int,
    headers: dict[str, str] | None,
    body_text: str | None,
    response_time_ms: float | None,
) -> dict[str, Any]:
    """Produce a sanitized, size-limited response snapshot for storage."""
    settings = get_settings()
    max_size = settings.max_response_body_size

    truncated: str | None = None
    if body_text is not None:
        if len(body_text) > max_size:
            truncated = (
                body_text[:max_size]
                + f"\n\n... [truncated, original {len(body_text)} bytes]"
            )
        else:
            truncated = body_text

    sanitized_headers = mask_mapping(dict(headers or {}))

    return {
        "status_code": status_code,
        "headers": sanitized_headers,
        "body_truncated": truncated,
        "response_time_ms": response_time_ms,
    }


def build_error_snapshot(
    error_message: str,
    request_snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a result snapshot for execution-level errors (timeout, connection failure, etc.)."""
    return {
        "status_code": None,
        "headers": None,
        "body_text": None,
        "body_json": None,
        "response_time_ms": None,
        "error_message": error_message,
    }
