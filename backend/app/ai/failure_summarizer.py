"""AI failure summarizer — calls AI to explain test failures."""

from __future__ import annotations

from typing import Any

from app.ai.mock_client import MockAiClient, get_mock_client


class SummarizeError(ValueError):
    """Raised when AI summarization fails."""


def summarize_failure(
    test_result: dict[str, Any],
    client: MockAiClient | None = None,
) -> dict[str, Any]:
    """Generate a failure summary for a test result.

    Returns a dict with: phenomenon, possible_causes, impact,
    suggested_checks, test_case_issue_possible, system_issue_possible.
    """
    if client is None:
        client = get_mock_client()

    result = client.summarize_failure(test_result)

    # Validate output
    required_keys = [
        "phenomenon",
        "possible_causes",
        "suggested_checks",
    ]
    for key in required_keys:
        if key not in result:
            raise SummarizeError(f'AI output missing required field: "{key}"')

    return result
