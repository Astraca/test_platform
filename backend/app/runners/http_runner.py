"""HTTP runner — executes test steps asynchronously via httpx.

All exceptions (timeout, connection failure, missing variables, etc.) are
converted to structured ``TestResultData`` — the runner never crashes.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.config import get_settings
from app.models.environment import Environment
from app.models.test_case import TestStep
from app.runners.assertion_engine import all_assertions_passed, evaluate_assertions
from app.runners.request_builder import build_request, build_request_snapshot
from app.runners.response_recorder import record_response
from app.runners.variable_engine import VariableContext, VariableMissingError


@dataclass
class StepResult:
    """Structured result of executing a single test step."""

    status: str = "pending"  # passed | failed | skipped | error
    request_snapshot: dict[str, Any] | None = None
    response_status_code: int | None = None
    response_headers: dict[str, Any] | None = None
    response_body_truncated: str | None = None
    response_time_ms: float | None = None
    assertion_results: list[dict[str, Any]] = field(default_factory=list)
    extracted_variables: dict[str, Any] = field(default_factory=dict)
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


async def execute_step(
    step: TestStep,
    environment: Environment,
    variable_context: VariableContext,
    client: httpx.AsyncClient | None = None,
) -> StepResult:
    """Execute a single test step asynchronously.

    1. Substitute variables.
    2. Build HTTP request.
    3. Execute via httpx.
    4. Record response.
    5. Evaluate assertions.
    6. Extract variables.

    All error paths are caught and returned as structured ``StepResult``.
    """
    result = StepResult()
    result.started_at = datetime.now(UTC)
    settings = get_settings()

    # 1. Build request (variable substitution happens inside)
    request = None
    request_snapshot: dict[str, Any] = {}
    try:
        request = build_request(step, environment, variable_context)
        request_snapshot = build_request_snapshot(step, request)
    except VariableMissingError as exc:
        result.status = "error"
        result.error_message = f"Variable substitution error: {exc}"
        result.finished_at = datetime.now(UTC)
        return result
    except FileNotFoundError as exc:
        result.status = "error"
        result.error_message = f"Fixture file not found: {exc}"
        result.finished_at = datetime.now(UTC)
        return result
    except Exception as exc:
        result.status = "error"
        result.error_message = f"Request build error: {exc}"
        result.finished_at = datetime.now(UTC)
        return result

    result.request_snapshot = request_snapshot

    # 2. Execute HTTP request
    timeout = (request.extensions or {}).get("timeout", 30)  # type: ignore[attr-defined]
    own_client = client is None

    try:
        if own_client:
            client = httpx.AsyncClient(timeout=httpx.Timeout(timeout))

        assert client is not None

        start = time.perf_counter()
        response = await client.send(request)
        elapsed_ms = (time.perf_counter() - start) * 1000

        # 3. Record response
        response_context = record_response(response, elapsed_ms)

        result.response_status_code = response_context["status_code"]
        result.response_headers = response_context["headers"]
        result.response_time_ms = elapsed_ms

        # Truncate body for storage
        max_body = settings.max_response_body_size
        body_text = response_context.get("body_text", "")
        if len(body_text) > max_body:
            result.response_body_truncated = body_text[:max_body] + (
                f"\n\n... [truncated, original {len(body_text)} bytes]"
            )
        else:
            result.response_body_truncated = body_text

        # 4. Evaluate assertions
        assertion_results = evaluate_assertions(step.assertions, response_context)
        result.assertion_results = assertion_results

        # 5. Extract variables
        extracted = variable_context.extract(
            step.extractors,
            response_context,
            response_context.get("headers"),
        )
        result.extracted_variables = extracted

        # 6. Determine status
        if all_assertions_passed(assertion_results):
            result.status = "passed"
        else:
            result.status = "failed"

    except httpx.TimeoutException as exc:
        result.status = "error"
        result.error_message = f"Request timeout after {timeout}s: {exc}"
    except httpx.ConnectError as exc:
        result.status = "error"
        result.error_message = f"Connection failed: {exc}"
    except httpx.RequestError as exc:
        result.status = "error"
        result.error_message = f"Request error: {exc}"
    except Exception as exc:
        result.status = "error"
        result.error_message = f"Unexpected error: {exc}"
    finally:
        if own_client and client is not None:
            await client.aclose()

    result.finished_at = datetime.now(UTC)
    return result


async def execute_steps(
    steps: list[TestStep],
    environment: Environment,
    variable_context: VariableContext,
) -> list[StepResult]:
    """Execute a sequence of steps, respecting ``continue_on_failure``.

    When a step fails and ``continue_on_failure`` is False, remaining steps
    are marked as ``skipped``.
    """
    results: list[StepResult] = []
    should_continue = True

    async with httpx.AsyncClient() as client:
        for step in steps:
            if not should_continue:
                skipped = StepResult(
                    status="skipped",
                    started_at=datetime.now(UTC),
                    finished_at=datetime.now(UTC),
                    error_message="Skipped due to previous step failure",
                )
                results.append(skipped)
                continue

            result = await execute_step(step, environment, variable_context, client=client)
            results.append(result)

            if result.status in ("failed", "error") and not step.continue_on_failure:
                should_continue = False

    return results
