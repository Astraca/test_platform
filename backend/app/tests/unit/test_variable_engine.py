"""Unit tests for the variable engine."""

import pytest

from app.runners.variable_engine import VariableContext, VariableMissingError

# ── construction ────────────────────────────────────────────────────────────


def test_empty_context():
    ctx = VariableContext()
    with pytest.raises(VariableMissingError):
        ctx.get("anything")


def test_initial_vars():
    ctx = VariableContext(environment_vars={"env": "prod"}, run_vars={"build": "123"})
    assert ctx.get("env") == "prod"
    assert ctx.get("build") == "123"


# ── set / get ───────────────────────────────────────────────────────────────


def test_set_and_get():
    ctx = VariableContext()
    ctx.set("token", "abc123", scope="case")
    assert ctx.get("token") == "abc123"


def test_set_step_scope():
    ctx = VariableContext()
    ctx.set("token", "step_value", scope="step")
    assert ctx.get("token") == "step_value"


def test_set_invalid_scope():
    ctx = VariableContext()
    with pytest.raises(ValueError):
        ctx.set("key", "value", scope="invalid_scope")


def test_get_optional_returns_default():
    ctx = VariableContext()
    assert ctx.get_optional("missing", "default") == "default"


def test_get_optional_returns_value():
    ctx = VariableContext(case_vars={"key": "val"})
    assert ctx.get_optional("key") == "val"


# ── scope priority ──────────────────────────────────────────────────────────


def test_scope_priority_step_over_case():
    ctx = VariableContext(case_vars={"name": "case_val"})
    ctx.set("name", "step_val", scope="step")
    assert ctx.get("name") == "step_val"


def test_scope_priority_case_over_suite():
    ctx = VariableContext(suite_vars={"name": "suite_val"}, case_vars={"name": "case_val"})
    assert ctx.get("name") == "case_val"


def test_scope_priority_suite_over_run():
    ctx = VariableContext(run_vars={"name": "run_val"}, suite_vars={"name": "suite_val"})
    assert ctx.get("name") == "suite_val"


def test_scope_priority_run_over_environment():
    ctx = VariableContext(
        environment_vars={"name": "env_val"},
        run_vars={"name": "run_val"},
    )
    assert ctx.get("name") == "run_val"


# ── substitution ────────────────────────────────────────────────────────────


def test_substitute_simple():
    ctx = VariableContext(case_vars={"name": "world"})
    assert ctx.substitute("Hello {{name}}!") == "Hello world!"


def test_substitute_multiple():
    ctx = VariableContext(case_vars={"first": "John", "last": "Doe"})
    assert ctx.substitute("{{first}} {{last}}") == "John Doe"


def test_substitute_no_variables():
    ctx = VariableContext()
    assert ctx.substitute("plain text") == "plain text"


def test_substitute_int_value():
    ctx = VariableContext(case_vars={"count": 42})
    assert ctx.substitute("count={{count}}") == "count=42"


def test_substitute_missing_raises():
    ctx = VariableContext()
    with pytest.raises(VariableMissingError, match="missing_var"):
        ctx.substitute("{{missing_var}}")


def test_substitute_non_string_returns_as_is():
    ctx = VariableContext()
    assert ctx.substitute_value(123) == 123


# ── substitute_mapping ──────────────────────────────────────────────────────


def test_substitute_mapping():
    ctx = VariableContext(case_vars={"host": "example.com"})
    result = ctx.substitute_mapping({"url": "https://{{host}}/api", "method": "GET"})
    assert result == {"url": "https://example.com/api", "method": "GET"}


# ── substitute_value recursive ──────────────────────────────────────────────


def test_substitute_value_nested():
    ctx = VariableContext(case_vars={"id": "123"})
    result = ctx.substitute_value({"data": {"ref": "{{id}}", "items": ["{{id}}", "fixed"]}})
    assert result == {"data": {"ref": "123", "items": ["123", "fixed"]}}


# ── extract from JSON ───────────────────────────────────────────────────────


def test_extract_json():
    ctx = VariableContext()
    extractors = [{"name": "user_id", "source": "json", "path": "$.data.id"}]
    response = {"body_json": {"data": {"id": 42}}}
    extracted = ctx.extract(extractors, response)
    assert extracted["user_id"] == 42
    assert ctx.get("user_id") == 42


def test_extract_json_nested():
    ctx = VariableContext()
    extractors = [{"name": "token", "source": "json", "path": "$.auth.access_token"}]
    response = {"body_json": {"auth": {"access_token": "tok123"}}}
    extracted = ctx.extract(extractors, response)
    assert extracted["token"] == "tok123"


def test_extract_json_array_element():
    ctx = VariableContext()
    extractors = [{"name": "first_item", "source": "json", "path": "$.items[0].name"}]
    response = {"body_json": {"items": [{"name": "first"}, {"name": "second"}]}}
    extracted = ctx.extract(extractors, response)
    assert extracted["first_item"] == "first"


def test_extract_json_missing_path():
    ctx = VariableContext()
    extractors = [{"name": "missing", "source": "json", "path": "$.nonexistent"}]
    response = {"body_json": {"data": {}}}
    extracted = ctx.extract(extractors, response)
    assert "missing" not in extracted


def test_extract_json_non_json_body():
    ctx = VariableContext()
    extractors = [{"name": "val", "source": "json", "path": "$.key"}]
    response = {"body_json": None}
    extracted = ctx.extract(extractors, response)
    assert "val" not in extracted


# ── extract from header ─────────────────────────────────────────────────────


def test_extract_header():
    ctx = VariableContext()
    extractors = [{"name": "auth", "source": "header", "path": "authorization"}]
    response = {"body_json": {}}
    headers = {"Authorization": "Bearer xyz", "Content-Type": "application/json"}
    extracted = ctx.extract(extractors, response, headers=headers)
    assert extracted["auth"] == "Bearer xyz"


def test_extract_header_missing():
    ctx = VariableContext()
    extractors = [{"name": "custom", "source": "header", "path": "x-custom"}]
    response = {"body_json": {}}
    headers = {"Content-Type": "application/json"}
    extracted = ctx.extract(extractors, response, headers=headers)
    assert "custom" not in extracted


# ── extract cookie ──────────────────────────────────────────────────────────


def test_extract_cookie_from_set_cookie():
    ctx = VariableContext()
    extractors = [{"name": "session", "source": "cookie", "path": "JSESSIONID"}]
    response = {"body_json": {}}
    headers = {"Set-Cookie": "JSESSIONID=abc123; Path=/; HttpOnly"}
    extracted = ctx.extract(extractors, response, headers=headers)
    assert extracted["session"] == "abc123"


# ── load_extracted ──────────────────────────────────────────────────────────


def test_load_extracted_bulk():
    ctx = VariableContext()
    ctx.load_extracted({"a": 1, "b": 2}, scope="case")
    assert ctx.get("a") == 1
    assert ctx.get("b") == 2


# ── snapshot ────────────────────────────────────────────────────────────────


def test_snapshot():
    ctx = VariableContext(environment_vars={"env": "prod"})
    ctx.set("step_var", "val", scope="step")
    snap = ctx.snapshot()
    assert snap["environment"]["env"] == "prod"
    assert snap["step"]["step_var"] == "val"
    # Ensure copy, not reference
    snap["step"]["step_var"] = "modified"
    assert ctx.get("step_var") == "val"
