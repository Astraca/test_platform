"""Test pack importer — persists parsed test pack assets into the database."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models.test_case import TestCase, TestStep
from app.models.test_suite import TestSuite, TestSuiteCase
from app.schemas.testpack import TestPackManifest


def import_manifest(
    db: Session,
    project_id: int,
    manifest: TestPackManifest,
) -> dict:
    """Import test pack cases and suites into a project.

    Returns a summary dict: ``{"cases": N, "suites": M, "warnings": [...]}``
    """
    warnings: list[str] = []
    case_map: dict[str, int] = {}  # case_name -> case_id
    created_cases = 0
    created_suites = 0

    # 1. Import cases
    for case_def in manifest.cases:
        tc = TestCase(
            project_id=project_id,
            name=f"[{manifest.metadata.name}] {case_def.name}",
            description=case_def.description,
            case_type=case_def.case_type,
            priority=case_def.priority,
            source="testpack",
            status="approved",
            tags=list(case_def.tags or []) + [manifest.metadata.name],
            preconditions={},
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        db.add(tc)
        db.flush()  # get tc.id

        for i, step_def in enumerate(case_def.steps):
            step = TestStep(
                test_case_id=tc.id,
                step_order=i + 1,
                name=step_def.name,
                method=step_def.method,
                path=step_def.path,
                headers=dict(step_def.headers),
                query_params=dict(step_def.query_params),
                request_body=dict(step_def.request_body or {}),
                form_data=dict(step_def.form_data or {}),
                file_refs=dict(step_def.file_refs or {}),
                assertions=list(step_def.assertions),
                extractors=list(step_def.extractors),
                continue_on_failure=step_def.continue_on_failure,
                timeout_seconds=step_def.timeout_seconds,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
            db.add(step)

        case_map[case_def.name] = tc.id
        created_cases += 1

    # 2. Import suites
    for suite_def in manifest.suites:
        suite = TestSuite(
            project_id=project_id,
            name=f"[{manifest.metadata.name}] {suite_def.name}",
            description=suite_def.description,
            source="testpack",
            tags=list(suite_def.tags or []) + [manifest.metadata.name],
            suite_variables=dict(suite_def.suite_variables),
            setup_steps=list(suite_def.setup_steps),
            teardown_steps=list(suite_def.teardown_steps),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        db.add(suite)
        db.flush()

        for order, case_ref in enumerate(suite_def.cases):
            case_id = case_map.get(case_ref)
            if case_id is None:
                warnings.append(f'Suite "{suite_def.name}": case "{case_ref}" not found, skipping')
                continue
            link = TestSuiteCase(
                suite_id=suite.id,
                test_case_id=case_id,
                execution_order=order + 1,
                enabled=True,
            )
            db.add(link)

        created_suites += 1

    db.commit()
    return {"cases": created_cases, "suites": created_suites, "warnings": warnings}
