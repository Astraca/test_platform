"""Test run business logic — orchestrates test execution."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.environment import Environment
from app.models.test_case import TestCase
from app.models.test_result import TestResult
from app.models.test_run import TestRun
from app.models.test_suite import TestSuite
from app.runners.http_runner import StepResult, execute_steps
from app.runners.variable_engine import VariableContext
from app.schemas.test_run import TestRunCreate


class TestRunExecutionError(ValueError):
    """Raised when test run parameters are invalid."""


def create_test_run(
    db: Session,
    project_id: int,
    payload: TestRunCreate,
    environment: Environment | None,
    suite: TestSuite | None,
) -> TestRun:
    """Create a test run record without executing."""
    run = TestRun(
        project_id=project_id,
        environment_id=payload.environment_id,
        suite_id=payload.suite_id,
        name=payload.name,
        trigger_type=payload.trigger_type,
        status="pending",
        run_variables=payload.run_variables,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


async def execute_test_run(
    db: Session,
    run: TestRun,
    environment: Environment,
    suite: TestSuite | None,
    test_cases: list[TestCase],
    run_variables: dict[str, Any],
) -> TestRun:
    """Execute a test run asynchronously and persist results.

    All errors are captured as structured ``TestResult`` records.
    """
    # Mark running
    run.status = "running"
    run.started_at = datetime.now(UTC)
    run.total_count = len(test_cases)
    db.commit()

    # Build variable context
    env_vars: dict[str, Any] = dict(environment.variables or {})
    # The environment address is always available, while run and suite values
    # retain their higher-priority override semantics in VariableContext.
    env_vars["base_url"] = environment.base_url

    suite_vars = dict(suite.suite_variables) if suite else {}

    var_context = VariableContext(
        environment_vars=env_vars,
        run_vars=dict(run_variables),
        suite_vars=suite_vars,
    )

    # Execute cases in sequence (order matters for variable passing)
    passed = 0
    failed = 0
    skipped = 0
    error = 0

    for test_case in test_cases:
        # Per-case variable scope
        case_vars: dict[str, Any] = {}
        var_context.load_extracted(case_vars, scope="case")

        steps = list(test_case.steps)
        if not steps:
            skipped += 1
            _save_result(
                db,
                run.id,
                test_case.id,
                status="skipped",
                error_message="No steps defined",
            )
            continue

        step_results = await execute_steps(steps, environment, var_context)

        # Determine case-level status from steps
        case_status = _compute_case_status(step_results)

        if case_status == "passed":
            passed += 1
        elif case_status == "failed":
            failed += 1
        elif case_status == "skipped":
            skipped += 1
        else:
            error += 1

        # Save individual step results as separate TestResult rows
        for sr in step_results:
            _save_result(
                db,
                run.id,
                test_case.id,
                status=sr.status,
                request_snapshot=sr.request_snapshot,
                response_status_code=sr.response_status_code,
                response_headers=sr.response_headers,
                response_body_truncated=sr.response_body_truncated,
                response_time_ms=sr.response_time_ms,
                assertion_results=sr.assertion_results,
                extracted_variables=sr.extracted_variables,
                error_message=sr.error_message,
                started_at=sr.started_at,
                finished_at=sr.finished_at,
            )

    # Finalize run
    run.passed_count = passed
    run.failed_count = failed
    run.skipped_count = skipped
    run.error_count = error
    run.finished_at = datetime.now(UTC)

    if error > 0 and passed + failed == 0:
        run.status = "error"
    elif failed > 0:
        run.status = "failed"
    else:
        run.status = "passed"

    db.commit()
    db.refresh(run)
    return run


def list_test_runs(db: Session, project_id: int) -> list[TestRun]:
    """List test runs for a project."""
    statement = (
        select(TestRun)
        .where(TestRun.project_id == project_id)
        .options(selectinload(TestRun.environment), selectinload(TestRun.suite))
        .order_by(TestRun.id.desc())
    )
    return list(db.scalars(statement).unique().all())


def get_test_run(db: Session, run_id: int) -> TestRun | None:
    """Return a test run by id, with results."""
    return db.scalars(
        select(TestRun)
        .where(TestRun.id == run_id)
        .options(
            selectinload(TestRun.environment),
            selectinload(TestRun.suite),
            selectinload(TestRun.results),
        )
    ).unique().first()


def cancel_test_run(db: Session, run: TestRun) -> TestRun:
    """Cancel a pending or running test run."""
    if run.status in ("pending", "running"):
        run.status = "canceled"
        run.finished_at = datetime.now(UTC)
        db.commit()
        db.refresh(run)
    return run


def get_run_results(db: Session, run_id: int) -> list[TestResult]:
    """Return all results for a test run."""
    statement = select(TestResult).where(TestResult.test_run_id == run_id).order_by(TestResult.id)
    return list(db.scalars(statement).all())


def assemble_test_cases(
    db: Session, suite: TestSuite | None, test_case_ids: list[int] | None
) -> list[TestCase]:
    """Resolve the list of test cases to execute."""
    if suite is not None:
        # Get enabled cases from suite, ordered by execution_order
        enabled_links = [link for link in suite.case_links if link.enabled]
        enabled_links.sort(key=lambda link: link.execution_order)
        cases: list[TestCase] = []
        for link in enabled_links:
            case = db.get(TestCase, link.test_case_id)
            if case is not None:
                cases.append(case)
        return cases

    if test_case_ids:
        cases = []
        for cid in test_case_ids:
            case = db.get(TestCase, cid)
            if case is not None:
                cases.append(case)
        return cases

    return []


# ── helpers ───────────────────────────────────────────────────────────────


def _compute_case_status(step_results: list[StepResult]) -> str:
    """Compute overall case status from step results."""
    if all(r.status == "skipped" for r in step_results):
        return "skipped"
    if any(r.status == "error" for r in step_results):
        return "error"
    if any(r.status == "failed" for r in step_results):
        return "failed"
    if any(r.status == "passed" for r in step_results):
        return "passed"
    return "error"


def _save_result(
    db: Session,
    test_run_id: int,
    test_case_id: int,
    status: str = "pending",
    request_snapshot: dict[str, Any] | None = None,
    response_status_code: int | None = None,
    response_headers: dict[str, Any] | None = None,
    response_body_truncated: str | None = None,
    response_time_ms: float | None = None,
    assertion_results: list[dict[str, Any]] | None = None,
    extracted_variables: dict[str, Any] | None = None,
    error_message: str | None = None,
    started_at: datetime | None = None,
    finished_at: datetime | None = None,
) -> TestResult:
    """Persist a single test result."""
    result = TestResult(
        test_run_id=test_run_id,
        test_case_id=test_case_id,
        status=status,
        request_snapshot=request_snapshot,
        response_status_code=response_status_code,
        response_headers=response_headers,
        response_body_truncated=response_body_truncated,
        response_time_ms=response_time_ms,
        assertion_results=assertion_results or [],
        extracted_variables=extracted_variables or {},
        error_message=error_message,
        started_at=started_at,
        finished_at=finished_at,
    )
    db.add(result)
    db.commit()
    return result
