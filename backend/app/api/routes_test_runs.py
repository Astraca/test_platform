"""Test run routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.test_run import TestResultRead, TestRunCreate, TestRunListRead, TestRunRead
from app.services import environment_service, project_service, quality_service, test_suite_service
from app.services.test_run_service import (
    assemble_test_cases,
    cancel_test_run,
    create_test_run,
    execute_test_run,
    get_run_results,
    get_test_run,
    list_test_runs,
)

router = APIRouter(prefix="/api", tags=["test-runs"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post(
    "/projects/{project_id}/test-runs",
    response_model=TestRunRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_and_run(
    project_id: int,
    payload: TestRunCreate,
    db: DbSession,
) -> TestRunRead:
    """Create a test run and execute it synchronously."""
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.runner_ready:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="测试执行器尚未接入",
        )

    project = project_service.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    # Resolve environment
    environment = None
    if payload.environment_id:
        environment = environment_service.get_environment(db, payload.environment_id)
        if environment is None:
            raise HTTPException(status_code=404, detail="Environment not found")

    # Resolve suite
    suite = None
    if payload.suite_id:
        suite = test_suite_service.get_test_suite(db, payload.suite_id)
        if suite is None or suite.project_id != project_id:
            raise HTTPException(status_code=404, detail="Test suite not found for project")

    # Assemble test cases
    test_cases = assemble_test_cases(db, suite, payload.test_case_ids)
    if not test_cases:
        raise HTTPException(
            status_code=400,
            detail="No test cases to execute. Provide a suite or test_case_ids.",
        )

    # Create run record
    run = create_test_run(db, project_id, payload, environment, suite)

    # Execute (synchronously for now)
    try:
        run = await execute_test_run(
            db,
            run,
            environment,  # type: ignore[arg-type]
            suite,
            test_cases,
            payload.run_variables,
        )
    except Exception:
        run.status = "error"
        if run.finished_at is None:
            from datetime import UTC, datetime

            run.finished_at = datetime.now(UTC)
        db.commit()
        db.refresh(run)

    return run


@router.get("/projects/{project_id}/test-runs", response_model=list[TestRunListRead])
def list_runs(project_id: int, db: DbSession) -> list[TestRunListRead]:
    """List test runs for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    runs = list_test_runs(db, project_id)
    return [TestRunListRead.model_validate(r) for r in runs]


@router.get("/test-runs/{run_id}", response_model=TestRunRead)
def get_run(run_id: int, db: DbSession) -> TestRunRead:
    """Get a test run with its results."""
    run = get_test_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Test run not found")
    return TestRunRead.model_validate(run)


@router.post("/test-runs/{run_id}/cancel", response_model=TestRunRead)
def cancel_run(run_id: int, db: DbSession) -> TestRunRead:
    """Cancel a test run."""
    run = get_test_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Test run not found")
    run = cancel_test_run(db, run)
    return TestRunRead.model_validate(run)


@router.get("/test-runs/{run_id}/results", response_model=list[TestResultRead])
def list_results(run_id: int, db: DbSession) -> list[TestResultRead]:
    """Get all results for a test run."""
    run = get_test_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Test run not found")
    results = get_run_results(db, run_id)
    return [TestResultRead.model_validate(r) for r in results]


@router.get("/test-runs/{run_id}/metrics")
def get_run_metrics(run_id: int, db: DbSession) -> dict:
    """Get quality metrics for a specific test run."""
    run = get_test_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Test run not found")
    quality_service.save_run_metrics(db, run.project_id, run_id)
    return {
        "run_id": run_id,
        "pass_rate": run.passed_count / run.total_count if run.total_count > 0 else None,
        "total": run.total_count,
        "passed": run.passed_count,
        "failed": run.failed_count,
        "skipped": run.skipped_count,
        "errors": run.error_count,
    }
