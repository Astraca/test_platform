"""Variable engine — manages variable substitution and extraction across scopes.

Variable format: ``{{variable_name}}``

Scope priority (high to low):
    step > case > suite > run > environment

Missing variables raise ``VariableMissingError`` — never silently replaced.
"""

from __future__ import annotations

import re
from typing import Any

_VARIABLE_PATTERN = re.compile(r"\{\{(\w+)\}\}")


class VariableMissingError(ValueError):
    """Raised when a referenced variable is not found in any scope."""


class VariableContext:
    """Multi-scope variable container for test execution."""

    def __init__(
        self,
        environment_vars: dict[str, Any] | None = None,
        run_vars: dict[str, Any] | None = None,
        suite_vars: dict[str, Any] | None = None,
        case_vars: dict[str, Any] | None = None,
    ) -> None:
        self._scopes: dict[str, dict[str, Any]] = {
            "step": {},
            "case": dict(case_vars or {}),
            "suite": dict(suite_vars or {}),
            "run": dict(run_vars or {}),
            "environment": dict(environment_vars or {}),
        }

    # ── get / set ───────────────────────────────────────────────────────

    def set(self, name: str, value: Any, scope: str = "case") -> None:
        """Store a variable in the given scope."""
        if scope not in self._scopes:
            raise ValueError(f"Unknown scope: {scope}")
        self._scopes[scope][name] = value

    def get(self, name: str) -> Any:
        """Look up a variable by name, respecting scope priority.

        Raises ``VariableMissingError`` if not found.
        """
        for scope_key in ("step", "case", "suite", "run", "environment"):
            scope = self._scopes[scope_key]
            if name in scope:
                return scope[name]
        raise VariableMissingError(f'Variable "{name}" not found in any scope')

    def get_optional(self, name: str, default: Any = None) -> Any:
        """Look up a variable or return *default*."""
        try:
            return self.get(name)
        except VariableMissingError:
            return default

    # ── substitution ────────────────────────────────────────────────────

    def substitute(self, text: str) -> str:
        """Replace all ``{{var}}`` references in *text*.

        Missing variables raise ``VariableMissingError``.
        """
        if not isinstance(text, str) or "{{" not in text:
            return text

        def _replacer(match: re.Match[str]) -> str:
            name = match.group(1)
            value = self.get(name)
            return str(value)

        return _VARIABLE_PATTERN.sub(_replacer, text)

    def substitute_mapping(self, mapping: dict[str, Any]) -> dict[str, Any]:
        """Substitute variables in all values of a mapping."""
        return {key: self.substitute_value(value) for key, value in mapping.items()}

    def substitute_value(self, value: Any) -> Any:
        """Recursively substitute variables in strings, dicts, and lists."""
        if isinstance(value, str):
            return self.substitute(value)
        if isinstance(value, dict):
            return {k: self.substitute_value(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.substitute_value(v) for v in value]
        return value

    # ── extraction ──────────────────────────────────────────────────────

    def extract(
        self,
        extractors: list[dict[str, Any]],
        response: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Run extractors against the response and store results in step scope.

        Each extractor dict:

        .. code-block:: json

            {
              "name": "variable_name",
              "source": "json | header | cookie",
              "path": "$.data.token"
            }

        Returns the extracted ``{name: value}`` dict.
        """
        extracted: dict[str, Any] = {}
        for ext in extractors:
            name = ext.get("name", "")
            source = ext.get("source", "json")
            path = ext.get("path", "$")

            if not name:
                continue

            value: Any = None
            if source == "json":
                body_json = response.get("body_json")
                value = _resolve_json_path(body_json, path)
            elif source == "header":
                resp_headers = {k.lower(): v for k, v in (headers or {}).items()}
                value = resp_headers.get(path.lower())
            elif source == "cookie":
                # extract from Set-Cookie or Cookie header
                cookie_header = (headers or {}).get("set-cookie") or (headers or {}).get(
                    "Set-Cookie"
                )
                value = _extract_cookie(cookie_header, path) if cookie_header else None

            if value is not None:
                self.set(name, value, scope="step")
                extracted[name] = value

        return extracted

    # ── bulk load ───────────────────────────────────────────────────────

    def load_extracted(self, variables: dict[str, Any], scope: str = "case") -> None:
        """Bulk-load variables into a given scope."""
        self._scopes[scope].update(variables)

    def snapshot(self) -> dict[str, dict[str, Any]]:
        """Return a shallow copy of all scopes (for debugging / records)."""
        return {k: dict(v) for k, v in self._scopes.items()}


# ── JSONPath helpers (shared with assertion engine) ──────────────────────


def _resolve_json_path(data: Any, path: str) -> Any | None:
    """Resolve a simple JSONPath expression.

    Supports: ``$.key``, ``$.key.sub``, ``$.key[0]``, ``$.key[*]``.
    """
    if data is None or not path.startswith("$"):
        return None
    segments = path[2:].strip()
    if not segments:
        return data
    current: Any = data
    for segment in segments.split("."):
        if segment.endswith("]"):
            key, _, idx = segment.partition("[")
            idx = idx.rstrip("]")
            if isinstance(current, dict):
                current = current.get(key)
            else:
                return None
            if idx == "*":
                continue
            elif idx.isdigit():
                if isinstance(current, list) and int(idx) < len(current):
                    current = current[int(idx)]
                else:
                    return None
            elif idx == "" and isinstance(current, list):
                continue
        else:
            if isinstance(current, dict):
                current = current.get(segment)
            else:
                current = None
        if current is None:
            break
    return current


def _extract_cookie(cookie_header: str, cookie_name: str) -> str | None:
    """Extract a cookie value from a ``Set-Cookie`` header string."""
    if not cookie_header or not cookie_name:
        return None
    for part in cookie_header.split(";"):
        part = part.strip()
        if "=" in part:
            key, _, value = part.partition("=")
            if key.strip().lower() == cookie_name.lower():
                return value.strip()
    return None
