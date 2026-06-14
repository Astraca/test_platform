"""Unit tests for the assertion engine."""

import pytest

from app.runners.assertion_engine import (
    all_assertions_passed,
    evaluate_assertions,
)


def _response_ctx(
    status: int = 200,
    response_time: float = 120.0,
    headers: dict[str, str] | None = None,
    body_text: str = '{"success": true, "data": {"id": 1, "items": [1, 2, 3]}}',
    body_json: dict | None = None,
) -> dict:
    """Build a minimal response context."""
    import json

    if body_json is None:
        try:
            body_json = json.loads(body_text)
        except (json.JSONDecodeError, TypeError):
            body_json = None
    return {
        "status_code": status,
        "response_time_ms": response_time,
        "headers": headers or {"content-type": "application/json"},
        "body_text": body_text,
        "body_json": body_json,
    }


# ── status_code ─────────────────────────────────────────────────────────────


def test_status_code_eq_passed():
    results = evaluate_assertions(
        [{"type": "status_code", "operator": "eq", "expected": 200}],
        _response_ctx(status=200),
    )
    assert results[0]["passed"] is True


def test_status_code_eq_failed():
    results = evaluate_assertions(
        [{"type": "status_code", "operator": "eq", "expected": 201}],
        _response_ctx(status=200),
    )
    assert results[0]["passed"] is False


def test_status_code_ne():
    results = evaluate_assertions(
        [{"type": "status_code", "operator": "ne", "expected": 404}],
        _response_ctx(status=200),
    )
    assert results[0]["passed"] is True


# ── response_time ───────────────────────────────────────────────────────────


def test_response_time_lt_passed():
    results = evaluate_assertions(
        [{"type": "response_time", "operator": "lt", "expected": 300}],
        _response_ctx(response_time=120.0),
    )
    assert results[0]["passed"] is True


def test_response_time_lt_failed():
    results = evaluate_assertions(
        [{"type": "response_time", "operator": "lt", "expected": 100}],
        _response_ctx(response_time=250.0),
    )
    assert results[0]["passed"] is False


# ── json_path_exists ────────────────────────────────────────────────────────


def test_json_path_exists_present():
    results = evaluate_assertions(
        [{"type": "json_path_exists", "path": "$.data.id"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is True


def test_json_path_exists_absent():
    results = evaluate_assertions(
        [{"type": "json_path_exists", "path": "$.data.nonexistent"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is False


def test_json_path_exists_non_json():
    results = evaluate_assertions(
        [{"type": "json_path_exists", "path": "$.key"}],
        _response_ctx(body_text="not json"),
    )
    assert results[0]["passed"] is False


# ── json_path_value ─────────────────────────────────────────────────────────


def test_json_path_value_eq():
    results = evaluate_assertions(
        [{"type": "json_path_value", "path": "$.success", "operator": "eq", "expected": True}],
        _response_ctx(),
    )
    assert results[0]["passed"] is True


def test_json_path_value_int():
    results = evaluate_assertions(
        [{"type": "json_path_value", "path": "$.data.id", "operator": "eq", "expected": 1}],
        _response_ctx(),
    )
    assert results[0]["passed"] is True


def test_json_path_value_contains():
    """The contains operator works on string values."""
    results = evaluate_assertions(
        [
            {
                "type": "json_path_value",
                "path": "$.message",
                "operator": "contains",
                "expected": "success",
            }
        ],
        _response_ctx(body_text='{"message": "operation success ok"}'),
    )
    assert results[0]["passed"] is True


# ── json_path_type ──────────────────────────────────────────────────────────


def test_json_path_type_array():
    results = evaluate_assertions(
        [{"type": "json_path_type", "path": "$.data.items", "expected": "list"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is True


def test_json_path_type_int():
    results = evaluate_assertions(
        [{"type": "json_path_type", "path": "$.data.id", "expected": "int"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is True


def test_json_path_type_mismatch():
    results = evaluate_assertions(
        [{"type": "json_path_type", "path": "$.data.id", "expected": "str"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is False


def test_json_path_type_null():
    results = evaluate_assertions(
        [{"type": "json_path_type", "path": "$.data.nonexistent", "expected": "null"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is True


# ── body_contains ───────────────────────────────────────────────────────────


def test_body_contains_found():
    results = evaluate_assertions(
        [{"type": "body_contains", "expected": "success"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is True


def test_body_contains_not_found():
    results = evaluate_assertions(
        [{"type": "body_contains", "expected": "failure"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is False


# ── json_array_length ───────────────────────────────────────────────────────


def test_json_array_length_gte():
    results = evaluate_assertions(
        [
            {
                "type": "json_array_length",
                "path": "$.data.items",
                "operator": "gte",
                "expected": 1,
            }
        ],
        _response_ctx(),
    )
    assert results[0]["passed"] is True


def test_json_array_length_eq():
    results = evaluate_assertions(
        [
            {
                "type": "json_array_length",
                "path": "$.data.items",
                "operator": "eq",
                "expected": 3,
            }
        ],
        _response_ctx(),
    )
    assert results[0]["passed"] is True


def test_json_array_length_failed():
    results = evaluate_assertions(
        [
            {
                "type": "json_array_length",
                "path": "$.data.items",
                "operator": "lt",
                "expected": 2,
            }
        ],
        _response_ctx(),
    )
    assert results[0]["passed"] is False


def test_json_array_length_non_list():
    results = evaluate_assertions(
        [
            {
                "type": "json_array_length",
                "path": "$.data.id",
                "operator": "gte",
                "expected": 0,
            }
        ],
        _response_ctx(),
    )
    assert results[0]["passed"] is False


# ── header_exists ───────────────────────────────────────────────────────────


def test_header_exists_present():
    results = evaluate_assertions(
        [{"type": "header_exists", "name": "content-type"}],
        _response_ctx(headers={"Content-Type": "application/json"}),
    )
    assert results[0]["passed"] is True


def test_header_exists_absent():
    results = evaluate_assertions(
        [{"type": "header_exists", "name": "x-custom"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is False


# ── header_value ────────────────────────────────────────────────────────────


def test_header_value_eq():
    results = evaluate_assertions(
        [
            {
                "type": "header_value",
                "name": "content-type",
                "operator": "eq",
                "expected": "application/json",
            }
        ],
        _response_ctx(headers={"Content-Type": "application/json"}),
    )
    assert results[0]["passed"] is True


def test_header_value_contains():
    results = evaluate_assertions(
        [
            {
                "type": "header_value",
                "name": "content-type",
                "operator": "contains",
                "expected": "json",
            }
        ],
        _response_ctx(headers={"Content-Type": "application/json"}),
    )
    assert results[0]["passed"] is True


def test_header_value_missing_header():
    results = evaluate_assertions(
        [
            {
                "type": "header_value",
                "name": "x-missing",
                "operator": "eq",
                "expected": "value",
            }
        ],
        _response_ctx(),
    )
    assert results[0]["passed"] is False


# ── regex ───────────────────────────────────────────────────────────────────


def test_regex_matched():
    results = evaluate_assertions(
        [{"type": "regex", "pattern": r'"success"\s*:\s*true'}],
        _response_ctx(),
    )
    assert results[0]["passed"] is True


def test_regex_no_match():
    results = evaluate_assertions(
        [{"type": "regex", "pattern": r'"status"\s*:\s*"error"'}],
        _response_ctx(),
    )
    assert results[0]["passed"] is False


def test_regex_invalid_pattern():
    results = evaluate_assertions(
        [{"type": "regex", "pattern": r"[invalid"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is False
    assert "Invalid regex" in results[0]["message"]


# ── unknown type ────────────────────────────────────────────────────────────


def test_unknown_assertion_type():
    results = evaluate_assertions(
        [{"type": "unknown_assertion", "expected": "value"}],
        _response_ctx(),
    )
    assert results[0]["passed"] is False
    assert "Unknown assertion type" in results[0]["message"]


# ── multiple assertions ─────────────────────────────────────────────────────


def test_multiple_assertions():
    results = evaluate_assertions(
        [
            {"type": "status_code", "operator": "eq", "expected": 200},
            {"type": "body_contains", "expected": "success"},
            {"type": "json_path_exists", "path": "$.data.id"},
        ],
        _response_ctx(),
    )
    assert len(results) == 3
    assert all(r["passed"] for r in results)


# ── all_assertions_passed ───────────────────────────────────────────────────


def test_all_assertions_passed_all_true():
    assert all_assertions_passed([{"passed": True}, {"passed": True}]) is True


def test_all_assertions_passed_some_false():
    assert all_assertions_passed([{"passed": True}, {"passed": False}]) is False


def test_all_assertions_passed_empty():
    assert all_assertions_passed([]) is True


# ── operators ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "operator,expected,actual,predicted",
    [
        ("eq", 200, 200, True),
        ("eq", 200, 201, False),
        ("ne", 200, 201, True),
        ("ne", 200, 200, False),
        ("gt", 5, 10, True),  # 10 > 5
        ("gt", 10, 5, False),  # 5 > 10 false
        ("gte", 10, 10, True),  # 10 >= 10
        ("gte", 10, 9, False),  # 9 >= 10 false
        ("lt", 10, 5, True),  # 5 < 10
        ("lt", 5, 10, False),  # 10 < 5 false
        ("lte", 5, 5, True),  # 5 <= 5
        ("lte", 5, 6, False),  # 6 <= 5 false
        ("contains", "world", "hello world", True),
        ("contains", "xyz", "hello world", False),
        ("not_contains", "xyz", "hello world", True),
        ("not_contains", "hello", "hello world", False),
        ("regex", r"\d+", "abc123def", True),
    ],
)
def test_operator_variants(operator, expected, actual, predicted):
    """Parametric test covering operator variety via status_code or json_path_value."""
    if operator in ("contains", "not_contains"):
        result = evaluate_assertions(
            [
                {
                    "type": "json_path_value",
                    "path": "$.msg",
                    "operator": operator,
                    "expected": expected,
                }
            ],
            _response_ctx(body_text='{"msg": "' + str(actual) + '"}'),
        )
    elif operator == "regex":
        result = evaluate_assertions(
            [{"type": "regex", "pattern": expected}],
            _response_ctx(body_text=str(actual)),
        )
    else:
        result = evaluate_assertions(
            [
                {
                    "type": "status_code",
                    "operator": operator,
                    "expected": expected,
                }
            ],
            _response_ctx(status=int(actual)),
        )
    assert result[0]["passed"] == predicted
