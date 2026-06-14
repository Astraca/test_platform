"""Assertion engine — evaluates assertions against HTTP responses.

All evaluation errors are captured as structured results; no exceptions propagate.
"""

from __future__ import annotations

import re
from typing import Any

# ── operator implementations ──────────────────────────────────────────────

_OPERATORS = {
    "eq": lambda actual, expected: actual == expected,
    "ne": lambda actual, expected: actual != expected,
    "gt": lambda actual, expected: actual > expected,
    "gte": lambda actual, expected: actual >= expected,
    "lt": lambda actual, expected: actual < expected,
    "lte": lambda actual, expected: actual <= expected,
    "contains": lambda actual, expected: isinstance(actual, str)
    and expected in actual,
    "not_contains": lambda actual, expected: isinstance(actual, str)
    and expected not in actual,
    "regex": lambda actual, expected: bool(
        re.search(expected, str(actual)) if isinstance(actual, str) else False
    ),
}


def _resolve_json_path(body_json: dict[str, Any] | None, path: str) -> Any | None:
    """Resolve a simple JSONPath expression.

    Supports: ``$.key``, ``$.key.sub``, ``$.key[0]``, ``$.key[*]``.
    Returns ``None`` when the path cannot be resolved.
    """
    if body_json is None or not path.startswith("$"):
        return None

    segments = path[2:].strip()
    if not segments:
        return body_json

    current: Any = body_json
    for segment in segments.split("."):
        if segment.endswith("]"):
            key, _, idx = segment.partition("[")
            idx = idx.rstrip("]")

            if isinstance(current, dict):
                current = current.get(key)
            elif current is None:
                return None

            if idx == "*":
                continue  # wildcard: keep the list as-is for length / type checks
            elif idx.isdigit():
                if isinstance(current, list) and int(idx) < len(current):
                    current = current[int(idx)]
                else:
                    return None
            elif idx == "" and isinstance(current, list):
                continue  # bare [] on list, no-op
        else:
            if isinstance(current, dict):
                current = current.get(segment)
            else:
                current = None
        if current is None:
            break
    return current


# ── assertion evaluators ──────────────────────────────────────────────────


def _evaluate_status_code(assertion: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
    expected = assertion.get("expected")
    operator_name = assertion.get("operator", "eq")
    actual = response.get("status_code")
    op = _OPERATORS.get(operator_name)
    passed = op(actual, expected) if op else False
    return {
        "type": "status_code",
        "passed": passed,
        "operator": operator_name,
        "expected": expected,
        "actual": actual,
        "message": _format_message(passed, operator_name, expected, actual),
    }


def _evaluate_response_time(assertion: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
    expected = assertion.get("expected")
    operator_name = assertion.get("operator", "lt")
    actual = response.get("response_time_ms")
    op = _OPERATORS.get(operator_name)
    passed = op(actual, expected) if op else False
    return {
        "type": "response_time",
        "passed": passed,
        "operator": operator_name,
        "expected": expected,
        "actual": actual,
        "message": _format_message(passed, operator_name, expected, actual, unit="ms"),
    }


def _evaluate_json_path_exists(
    assertion: dict[str, Any], response: dict[str, Any]
) -> dict[str, Any]:
    path = assertion.get("path", "$")
    value = _resolve_json_path(response.get("body_json"), path)
    passed = value is not None
    return {
        "type": "json_path_exists",
        "passed": passed,
        "path": path,
        "expected": "present",
        "actual": "present" if passed else "absent",
        "message": f'Path "{path}" exists' if passed else f'Path "{path}" not found',
    }


def _evaluate_json_path_value(
    assertion: dict[str, Any], response: dict[str, Any]
) -> dict[str, Any]:
    path = assertion.get("path", "$")
    expected = assertion.get("expected")
    operator_name = assertion.get("operator", "eq")
    actual = _resolve_json_path(response.get("body_json"), path)
    op = _OPERATORS.get(operator_name)
    passed = op(actual, expected) if op else False
    return {
        "type": "json_path_value",
        "passed": passed,
        "path": path,
        "operator": operator_name,
        "expected": expected,
        "actual": _truncate_value(actual),
        "message": _format_message(passed, operator_name, expected, _truncate_value(actual)),
    }


def _evaluate_json_path_type(
    assertion: dict[str, Any], response: dict[str, Any]
) -> dict[str, Any]:
    path = assertion.get("path", "$")
    expected = assertion.get("expected", "string")
    value = _resolve_json_path(response.get("body_json"), path)
    actual = type(value).__name__ if value is not None else "null"
    passed = actual == expected
    return {
        "type": "json_path_type",
        "passed": passed,
        "path": path,
        "expected": expected,
        "actual": actual,
        "message": f'Expected type "{expected}" got "{actual}"'
        if not passed
        else f'Type is "{actual}"',
    }


def _evaluate_body_contains(assertion: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
    expected = assertion.get("expected", "")
    body_text = response.get("body_text", "")
    passed = expected in body_text
    return {
        "type": "body_contains",
        "passed": passed,
        "expected": expected,
        "actual": _truncate_value(body_text),
        "message": "Substring found" if passed else "Substring not found in response body",
    }


def _evaluate_json_array_length(
    assertion: dict[str, Any], response: dict[str, Any]
) -> dict[str, Any]:
    path = assertion.get("path", "$")
    expected = assertion.get("expected")
    operator_name = assertion.get("operator", "gte")
    value = _resolve_json_path(response.get("body_json"), path)
    actual = len(value) if isinstance(value, list) else -1
    op = _OPERATORS.get(operator_name)
    passed = op(actual, expected) if op else False
    return {
        "type": "json_array_length",
        "passed": passed,
        "path": path,
        "operator": operator_name,
        "expected": expected,
        "actual": actual,
        "message": _format_message(passed, operator_name, expected, actual),
    }


def _evaluate_header_exists(
    assertion: dict[str, Any], response: dict[str, Any]
) -> dict[str, Any]:
    header_name = assertion.get("name", "").lower()
    headers = {k.lower(): v for k, v in (response.get("headers") or {}).items()}
    passed = header_name in headers
    return {
        "type": "header_exists",
        "passed": passed,
        "name": header_name,
        "expected": "present",
        "actual": "present" if passed else "absent",
        "message": (
            f'Header "{header_name}" exists'
            if passed
            else f'Header "{header_name}" not found'
        ),
    }


def _evaluate_header_value(assertion: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
    header_name = assertion.get("name", "").lower()
    expected = assertion.get("expected")
    operator_name = assertion.get("operator", "eq")
    headers = {k.lower(): v for k, v in (response.get("headers") or {}).items()}
    actual = headers.get(header_name)
    op = _OPERATORS.get(operator_name)
    passed = op(actual, expected) if op and actual is not None else False
    return {
        "type": "header_value",
        "passed": passed,
        "name": header_name,
        "operator": operator_name,
        "expected": expected,
        "actual": actual,
        "message": _format_message(passed, operator_name, expected, actual),
    }


def _evaluate_regex(assertion: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
    pattern = assertion.get("pattern", "")
    body_text = response.get("body_text", "")
    try:
        match = bool(re.search(pattern, body_text))
        passed = match
    except re.error as exc:
        return {
            "type": "regex",
            "passed": False,
            "pattern": pattern,
            "expected": "regex match",
            "actual": f"regex error: {exc}",
            "message": f"Invalid regex pattern: {exc}",
        }
    return {
        "type": "regex",
        "passed": passed,
        "pattern": pattern,
        "expected": "regex match",
        "actual": "matched" if passed else "no match",
        "message": "Regex matched" if passed else "Regex did not match",
    }


# ── dispatcher ────────────────────────────────────────────────────────────

_EVALUATORS = {
    "status_code": _evaluate_status_code,
    "response_time": _evaluate_response_time,
    "json_path_exists": _evaluate_json_path_exists,
    "json_path_value": _evaluate_json_path_value,
    "json_path_type": _evaluate_json_path_type,
    "body_contains": _evaluate_body_contains,
    "json_array_length": _evaluate_json_array_length,
    "header_exists": _evaluate_header_exists,
    "header_value": _evaluate_header_value,
    "regex": _evaluate_regex,
}


# ── helpers ───────────────────────────────────────────────────────────────


def _truncate_value(value: Any, max_len: int = 200) -> Any:
    """Truncate long values for display in assertion results."""
    if isinstance(value, str) and len(value) > max_len:
        return value[:max_len] + "..."
    return value


def _format_message(
    passed: bool,
    operator: str,
    expected: Any,
    actual: Any,
    unit: str = "",
) -> str:
    """Produce a human-readable assertion message."""
    verb = "passed" if passed else "failed"
    actual_str = f"{actual}{unit}" if unit else f"{actual}"
    expected_str = f"{expected}{unit}" if unit else f"{expected}"
    return f"{verb}: expected {operator} {expected_str}, got {actual_str}"


# ── public API ────────────────────────────────────────────────────────────


def evaluate_assertions(
    assertions: list[dict[str, Any]], response_context: dict[str, Any]
) -> list[dict[str, Any]]:
    """Evaluate a list of assertions against a response context.

    ``response_context`` must contain:

    - ``status_code``: int
    - ``response_time_ms``: float
    - ``headers``: dict[str, str]
    - ``body_text``: str
    - ``body_json``: dict | None (parsed JSON, None if body is not JSON)

    Returns a list of structured assertion result dicts, one per assertion.
    Each result contains at minimum: ``type``, ``passed``, ``expected``,
    ``actual``, ``message``.
    """
    results: list[dict[str, Any]] = []
    for assertion in assertions:
        assertion_type = assertion.get("type", "")
        evaluator = _EVALUATORS.get(assertion_type)
        if evaluator is None:
            results.append(
                {
                    "type": assertion_type or "unknown",
                    "passed": False,
                    "expected": "valid assertion type",
                    "actual": f"unknown type: {assertion_type}",
                    "message": f"Unknown assertion type: {assertion_type}",
                }
            )
            continue
        try:
            result = evaluator(assertion, response_context)
        except Exception as exc:
            result = {
                "type": assertion_type,
                "passed": False,
                "expected": assertion.get("expected"),
                "actual": f"evaluation error: {exc}",
                "message": f"Assertion evaluation error: {exc}",
            }
        results.append(result)
    return results


def all_assertions_passed(results: list[dict[str, Any]]) -> bool:
    """Return True when every assertion result passed."""
    return all(r.get("passed", False) for r in results)
