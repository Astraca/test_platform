"""Mock AI client — returns deterministic responses for testing."""

from __future__ import annotations

from typing import Any


class MockAiClient:
    """A mock AI provider that returns predefined JSON responses."""

    def generate_test_cases(
        self,
        endpoint: dict[str, Any],
        context: dict[str, Any],
        count: int = 3,
    ) -> list[dict[str, Any]]:
        """Generate mock test cases for an endpoint."""
        method = endpoint.get("method", "GET")
        path = endpoint.get("path", "/api/items")
        summary = endpoint.get("summary", "API endpoint")

        cases: list[dict[str, Any]] = []
        for i in range(count):
            cases.append(
                {
                    "name": f"[AI] {summary} — scenario {i + 1}",
                    "case_type": "api",
                    "priority": "P2",
                    "description": f"AI-generated test case for {method} {path}",
                    "steps": [
                        {
                            "name": f"Send {method} request",
                            "method": method,
                            "path": path,
                            "headers": {},
                            "query_params": {},
                            "request_body": _mock_body(method, i),
                            "assertions": [
                                {
                                    "type": "status_code",
                                    "operator": "eq",
                                    "expected": 200 if i == 0 else 201,
                                },
                                {
                                    "type": "json_path_exists",
                                    "path": "$.data",
                                },
                            ],
                            "extractors": [],
                        }
                    ],
                }
            )
        return cases

    def summarize_failure(self, test_result: dict[str, Any]) -> dict[str, Any]:
        """Generate a mock failure summary."""
        status = test_result.get("response_status_code", 0)
        error = test_result.get("error_message", "")

        if status and status >= 500:
            return {
                "phenomenon": f"Server returned HTTP {status}",
                "possible_causes": [
                    "Unhandled server-side exception",
                    "Downstream service unavailable",
                    "Database connection error",
                ],
                "impact": "The tested flow is blocked by server error.",
                "suggested_checks": [
                    "Check server error logs",
                    "Verify downstream service health",
                    "Check database connectivity",
                ],
                "test_case_issue_possible": False,
                "system_issue_possible": True,
            }

        if status and status >= 400:
            return {
                "phenomenon": f"Client error: HTTP {status}",
                "possible_causes": [
                    "Invalid request parameters",
                    "Missing required authentication",
                    "Request payload validation failure",
                ],
                "impact": "The request was rejected by the server.",
                "suggested_checks": [
                    "Review request payload against API spec",
                    "Verify authentication headers",
                    "Check parameter format",
                ],
                "test_case_issue_possible": True,
                "system_issue_possible": False,
            }

        if error:
            return {
                "phenomenon": f"Request execution error: {error}",
                "possible_causes": [
                    "Network connectivity issue",
                    "Request timeout",
                    "Invalid target URL",
                ],
                "impact": "The test could not be executed.",
                "suggested_checks": [
                    "Verify target service is running",
                    "Check network connectivity",
                    "Review environment configuration",
                ],
                "test_case_issue_possible": True,
                "system_issue_possible": True,
            }

        return {
            "phenomenon": "Test assertion failed",
            "possible_causes": [
                "Response did not match expected values",
                "API behaviour changed",
            ],
            "impact": "Test case assertion not met.",
            "suggested_checks": [
                "Compare response with expected schema",
                "Check for API version changes",
            ],
            "test_case_issue_possible": True,
            "system_issue_possible": False,
        }


def _mock_body(method: str, scenario_index: int) -> dict[str, Any] | None:
    """Return a mock request body for POST/PUT/PATCH methods."""
    if method.upper() in ("POST", "PUT", "PATCH"):
        return {"name": f"test-item-{scenario_index + 1}", "value": scenario_index * 10}
    return None


def get_mock_client() -> MockAiClient:
    """Return a cached mock AI client instance."""
    return MockAiClient()
