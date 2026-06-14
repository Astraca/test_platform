"""Unit tests for the HTTP runner."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
import respx
from httpx import Response

from app.models.environment import Environment
from app.models.test_case import TestStep
from app.runners.http_runner import StepResult, execute_step, execute_steps
from app.runners.variable_engine import VariableContext


def _make_environment(
    base_url: str = "http://test.local",
    auth_type: str = "none",
    timeout: int = 30,
) -> Environment:
    """Build an Environment stub for testing."""
    return Environment(
        id=1,
        project_id=1,
        name="test env",
        base_url=base_url,
        auth_type=auth_type,
        auth_config_encrypted={},
        request_timeout_seconds=timeout,
        is_default=True,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


def _make_step(
    name: str = "test step",
    method: str = "GET",
    path: str = "/api/test",
    headers: dict[str, Any] | None = None,
    request_body: dict[str, Any] | None = None,
    form_data: dict[str, Any] | None = None,
    file_refs: dict[str, Any] | None = None,
    assertions: list[dict[str, Any]] | None = None,
    extractors: list[dict[str, Any]] | None = None,
    timeout_seconds: int | None = None,
    continue_on_failure: bool = False,
) -> TestStep:
    """Build a TestStep stub for testing."""
    return TestStep(
        id=1,
        test_case_id=1,
        step_order=1,
        name=name,
        method=method,
        path=path,
        headers=headers or {},
        query_params={},
        request_body=request_body or {},
        form_data=form_data or {},
        file_refs=file_refs or {},
        assertions=assertions or [],
        extractors=extractors or [],
        continue_on_failure=continue_on_failure,
        timeout_seconds=timeout_seconds,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


# ── success path ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_execute_step_success(respx_mock: respx.MockRouter):
    """Execute a step that returns 200 and passes assertions."""
    respx_mock.get("http://test.local/api/test").mock(
        return_value=Response(200, json={"success": True, "data": {"id": 1}})
    )

    step = _make_step(
        path="/api/test",
        assertions=[{"type": "status_code", "operator": "eq", "expected": 200}],
    )
    env = _make_environment()
    ctx = VariableContext()

    result = await execute_step(step, env, ctx)

    assert result.status == "passed"
    assert result.response_status_code == 200
    assert result.response_time_ms is not None
    assert result.response_time_ms > 0
    assert len(result.assertion_results) == 1
    assert result.assertion_results[0]["passed"] is True


@pytest.mark.asyncio
async def test_execute_step_with_variable_substitution(respx_mock: respx.MockRouter):
    """Variables in path should be substituted."""
    respx_mock.get("http://test.local/api/users/42").mock(
        return_value=Response(200, json={"id": 42})
    )

    step = _make_step(path="/api/users/{{user_id}}")
    env = _make_environment()
    ctx = VariableContext(case_vars={"user_id": 42})

    result = await execute_step(step, env, ctx)

    assert result.status == "passed"


@pytest.mark.asyncio
async def test_execute_step_post_with_body(respx_mock: respx.MockRouter):
    """POST request with JSON body."""
    respx_mock.post("http://test.local/api/items").mock(
        return_value=Response(201, json={"id": 10})
    )

    step = _make_step(
        name="create item",
        method="POST",
        path="/api/items",
        request_body={"name": "test item", "price": 99},
        assertions=[{"type": "status_code", "operator": "eq", "expected": 201}],
    )
    env = _make_environment()
    ctx = VariableContext()

    result = await execute_step(step, env, ctx)
    assert result.status == "passed"


# ── assertion failure ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_execute_step_assertion_failed(respx_mock: respx.MockRouter):
    """Step returns 200 but assertion expects 201."""
    respx_mock.get("http://test.local/api/test").mock(
        return_value=Response(200, json={})
    )

    step = _make_step(
        assertions=[{"type": "status_code", "operator": "eq", "expected": 201}],
    )
    env = _make_environment()
    ctx = VariableContext()

    result = await execute_step(step, env, ctx)
    assert result.status == "failed"
    assert result.assertion_results[0]["passed"] is False


# ── variable extraction ─────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_execute_step_extract_variable(respx_mock: respx.MockRouter):
    """Extract a value from the JSON response."""
    respx_mock.post("http://test.local/api/login").mock(
        return_value=Response(200, json={"token": "secret-token"})
    )

    step = _make_step(
        method="POST",
        path="/api/login",
        extractors=[{"name": "auth_token", "source": "json", "path": "$.token"}],
    )
    env = _make_environment()
    ctx = VariableContext()

    result = await execute_step(step, env, ctx)
    assert result.status == "passed"
    assert result.extracted_variables.get("auth_token") == "secret-token"
    assert ctx.get("auth_token") == "secret-token"


# ── timeout ─────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_execute_step_timeout(respx_mock: respx.MockRouter):
    """Request times out."""
    respx_mock.get("http://test.local/api/slow").mock(side_effect=httpx.TimeoutException("timeout"))

    step = _make_step(path="/api/slow", timeout_seconds=1)
    env = _make_environment(timeout=1)
    ctx = VariableContext()

    result = await execute_step(step, env, ctx)
    assert result.status == "error"
    assert "timeout" in (result.error_message or "").lower()


# ── connection failure ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_execute_step_connection_failure(respx_mock: respx.MockRouter):
    """Connection fails."""
    respx_mock.get("http://test.local/api/down").mock(
        side_effect=httpx.ConnectError("connection refused")
    )

    step = _make_step(path="/api/down")
    env = _make_environment()
    ctx = VariableContext()

    result = await execute_step(step, env, ctx)
    assert result.status == "error"
    assert "connection" in (result.error_message or "").lower()


# ── variable missing ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_execute_step_missing_variable():
    """Missing variable in path causes error."""
    step = _make_step(path="/api/{{missing_var}}")
    env = _make_environment()
    ctx = VariableContext()

    result = await execute_step(step, env, ctx)
    assert result.status == "error"
    assert "Variable" in (result.error_message or "")


# ── fixture file missing ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_execute_step_fixture_not_found():
    """Missing fixture file causes error."""
    step = _make_step(
        method="POST",
        path="/api/upload",
        file_refs={"file": "/nonexistent/path.csv"},
    )
    env = _make_environment()
    ctx = VariableContext()

    result = await execute_step(step, env, ctx)
    assert result.status == "error"
    assert "Fixture" in (result.error_message or "")


# ── execute_steps sequence ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_execute_steps_all_pass(respx_mock: respx.MockRouter):
    """All steps pass, all get executed."""
    respx_mock.get("http://test.local/api/step1").mock(return_value=Response(200, json={}))
    respx_mock.get("http://test.local/api/step2").mock(return_value=Response(200, json={}))

    step1 = _make_step(name="s1", path="/api/step1")
    step2 = _make_step(name="s2", path="/api/step2")
    env = _make_environment()
    ctx = VariableContext()

    results = await execute_steps([step1, step2], env, ctx)
    assert len(results) == 2
    assert all(r.status == "passed" for r in results)


@pytest.mark.asyncio
async def test_execute_steps_stop_on_failure(respx_mock: respx.MockRouter):
    """First step fails with continue_on_failure=False, second is skipped."""
    respx_mock.get("http://test.local/api/fail").mock(
        return_value=Response(500, json={"error": "fail"})
    )
    respx_mock.get("http://test.local/api/next").mock(return_value=Response(200, json={}))

    step1 = _make_step(
        name="fail step",
        path="/api/fail",
        assertions=[{"type": "status_code", "operator": "eq", "expected": 200}],
        continue_on_failure=False,
    )
    step2 = _make_step(name="next step", path="/api/next")
    env = _make_environment()
    ctx = VariableContext()

    results = await execute_steps([step1, step2], env, ctx)
    assert len(results) == 2
    assert results[0].status == "failed"
    assert results[1].status == "skipped"


@pytest.mark.asyncio
async def test_execute_steps_continue_on_failure(respx_mock: respx.MockRouter):
    """First step fails but continue_on_failure=True, second still executes."""
    respx_mock.get("http://test.local/api/fail").mock(
        return_value=Response(500, json={"error": "fail"})
    )
    respx_mock.get("http://test.local/api/next").mock(return_value=Response(200, json={}))

    step1 = _make_step(
        name="fail step",
        path="/api/fail",
        assertions=[{"type": "status_code", "operator": "eq", "expected": 200}],
        continue_on_failure=True,
    )
    step2 = _make_step(name="next step", path="/api/next")
    env = _make_environment()
    ctx = VariableContext()

    results = await execute_steps([step1, step2], env, ctx)
    assert len(results) == 2
    assert results[0].status == "failed"
    assert results[1].status == "passed"


# ── response body truncation ────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_execute_step_truncates_large_body(respx_mock: respx.MockRouter, monkeypatch):
    """Large response bodies should be truncated."""
    mock_settings = type("S", (), {"max_response_body_size": 100})()
    monkeypatch.setattr("app.runners.http_runner.get_settings", lambda: mock_settings)

    large_data = {"key": "x" * 500}
    respx_mock.get("http://test.local/api/large").mock(
        return_value=Response(200, json=large_data)
    )

    step = _make_step(path="/api/large")
    env = _make_environment()
    ctx = VariableContext()

    result = await execute_step(step, env, ctx)
    assert result.response_body_truncated is not None
    assert "truncated" in result.response_body_truncated


# ── StepResult dataclass ─────────────────────────────────────────────────────


def test_step_result_defaults():
    sr = StepResult()
    assert sr.status == "pending"
    assert sr.assertion_results == []
    assert sr.extracted_variables == {}
    assert sr.error_message is None
