"""AI test case generator — calls the AI provider and validates output."""

from __future__ import annotations

from typing import Any

from app.ai.mock_client import MockAiClient, get_mock_client


class CaseGenerationError(ValueError):
    """Raised when AI output fails validation."""


def generate_test_cases(
    endpoint: dict[str, Any],
    context: dict[str, Any],
    count: int = 3,
    client: MockAiClient | None = None,
) -> list[dict[str, Any]]:
    """Generate test case drafts from an endpoint specification.

    Returns a list of case dicts that pass schema validation.
    """
    if client is None:
        client = get_mock_client()

    raw = client.generate_test_cases(endpoint, context, count)

    # Validate output structure
    if not isinstance(raw, list):
        raise CaseGenerationError("AI output is not a JSON array")
    if len(raw) == 0:
        raise CaseGenerationError("AI output is an empty array")

    validated: list[dict[str, Any]] = []
    for i, case in enumerate(raw):
        _validate_case_dict(case, i)
        validated.append(case)

    return validated


def _validate_case_dict(case: dict[str, Any], index: int) -> None:
    """Validate a single AI-generated case dict."""
    if not isinstance(case, dict):
        raise CaseGenerationError(f"Case {index} is not a JSON object")

    name = case.get("name")
    if not name or not isinstance(name, str):
        raise CaseGenerationError(f"Case {index} has no valid name")

    steps = case.get("steps")
    if not isinstance(steps, list) or len(steps) == 0:
        raise CaseGenerationError(f'Case "{name}" has no steps')

    for j, step in enumerate(steps):
        if not isinstance(step, dict):
            raise CaseGenerationError(f'Step {j} in case "{name}" is not a JSON object')
        if not step.get("method"):
            raise CaseGenerationError(f'Step {j} in case "{name}" has no method')
        if not step.get("path"):
            raise CaseGenerationError(f'Step {j} in case "{name}" has no path')

        assertions = step.get("assertions")
        if not isinstance(assertions, list):
            raise CaseGenerationError(f'Step {j} in case "{name}": assertions must be a list')
        for k, assertion in enumerate(assertions):
            if not isinstance(assertion, dict):
                raise CaseGenerationError(
                    f'Assertion {k} in step {j} in case "{name}" is not a JSON object'
                )
            if not assertion.get("type"):
                raise CaseGenerationError(f'Assertion {k} in step {j} in case "{name}" has no type')
