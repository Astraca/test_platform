"""Test pack validator — validates test pack structure and content."""

from __future__ import annotations

from app.schemas.testpack import TestPackManifest


class TestPackValidationError(ValueError):
    """Raised when a test pack fails validation."""


def validate_manifest(manifest: TestPackManifest) -> list[str]:
    """Validate a test pack manifest and return a list of warnings.

    Raises ``TestPackValidationError`` on critical issues.
    """
    warnings: list[str] = []

    # Validate metadata
    if not manifest.metadata.name:
        raise TestPackValidationError("metadata.name is required")
    if not manifest.metadata.version:
        raise TestPackValidationError("metadata.version is required")
    if not manifest.metadata.target_type:
        warnings.append("metadata.target_type is empty, defaulting to generic_api")

    # Validate cases
    for case in manifest.cases:
        if not case.name:
            raise TestPackValidationError("Case has no name")
        if len(case.steps) < 1:
            raise TestPackValidationError(f'Case "{case.name}" has no steps')
        for i, step in enumerate(case.steps):
            if not step.method:
                raise TestPackValidationError(f'Step {i + 1} in case "{case.name}" has no method')
            if not step.path:
                raise TestPackValidationError(f'Step {i + 1} in case "{case.name}" has no path')

    # Validate suites
    case_names = {case.name for case in manifest.cases}
    for suite in manifest.suites:
        if not suite.name:
            raise TestPackValidationError("Suite has no name")
        for ref in suite.cases:
            if ref not in case_names:
                warnings.append(f'Suite "{suite.name}" references unknown case "{ref}"')

    return warnings
