"""Test suite routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.test_run import TestRunCreate, TestRunRead
from app.schemas.test_suite import (
    TestSuiteCaseAdd,
    TestSuiteCaseReorderItem,
    TestSuiteCreate,
    TestSuiteRead,
    TestSuiteUpdate,
)
from app.services import environment_service, project_service, test_suite_service
from app.services.test_run_service import (
    assemble_test_cases,
    create_test_run,
    execute_test_run,
)
from app.services.test_suite_service import TestCaseProjectMismatchError

router = APIRouter(prefix="/api", tags=["test-suites"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post(
    "/projects/{project_id}/test-suites",
    response_model=TestSuiteRead,
    status_code=status.HTTP_201_CREATED,
)
def create_test_suite(project_id: int, payload: TestSuiteCreate, db: DbSession) -> TestSuiteRead:
    """Create a test suite."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return test_suite_service.create_test_suite(db, project_id, payload)


@router.get("/projects/{project_id}/test-suites", response_model=list[TestSuiteRead])
def list_test_suites(project_id: int, db: DbSession) -> list[TestSuiteRead]:
    """List test suites for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return test_suite_service.list_test_suites(db, project_id)


@router.get("/test-suites/{suite_id}", response_model=TestSuiteRead)
def get_test_suite(suite_id: int, db: DbSession) -> TestSuiteRead:
    """Get a test suite."""
    suite = test_suite_service.get_test_suite(db, suite_id)
    if suite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found")
    return suite


@router.put("/test-suites/{suite_id}", response_model=TestSuiteRead)
def update_test_suite(suite_id: int, payload: TestSuiteUpdate, db: DbSession) -> TestSuiteRead:
    """Update a test suite."""
    suite = test_suite_service.get_test_suite(db, suite_id)
    if suite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found")
    return test_suite_service.update_test_suite(db, suite, payload)


@router.delete("/test-suites/{suite_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_suite(suite_id: int, db: DbSession) -> Response:
    """Delete a test suite."""
    suite = test_suite_service.get_test_suite(db, suite_id)
    if suite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found")
    test_suite_service.delete_test_suite(db, suite)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/test-suites/{suite_id}/cases", response_model=TestSuiteRead)
def add_case_to_suite(suite_id: int, payload: TestSuiteCaseAdd, db: DbSession) -> TestSuiteRead:
    """Add a test case to a suite."""
    suite = test_suite_service.get_test_suite(db, suite_id)
    if suite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found")
    try:
        return test_suite_service.add_case_to_suite(db, suite, payload)
    except TestCaseProjectMismatchError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.put("/test-suites/{suite_id}/cases/reorder", response_model=TestSuiteRead)
def reorder_suite_cases(
    suite_id: int, payload: list[TestSuiteCaseReorderItem], db: DbSession
) -> TestSuiteRead:
    """Reorder test cases in a suite."""
    suite = test_suite_service.get_test_suite(db, suite_id)
    if suite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found")
    try:
        return test_suite_service.reorder_suite_cases(db, suite, payload)
    except TestCaseProjectMismatchError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/test-suites/{suite_id}/run",
    response_model=TestRunRead,
    status_code=status.HTTP_201_CREATED,
)
async def run_test_suite(suite_id: int, db: DbSession) -> TestRunRead:
    """Run a test suite immediately."""
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.runner_ready:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="测试执行器尚未接入",
        )

    suite = test_suite_service.get_test_suite(db, suite_id)
    if suite is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found")

    # Find default environment
    envs = environment_service.list_environments(db, suite.project_id)
    environment = next((e for e in envs if e.is_default), envs[0] if envs else None)
    if environment is None:
        raise HTTPException(status_code=400, detail="No environment configured for this project")

    run_payload = TestRunCreate(
        name=f"Run: {suite.name}",
        trigger_type="manual",
        suite_id=suite_id,
        run_variables={},
    )
    run = create_test_run(db, suite.project_id, run_payload, environment, suite)

    cases = assemble_test_cases(db, suite, None)
    if not cases:
        raise HTTPException(status_code=400, detail="Suite has no executable test cases")

    try:
        run = await execute_test_run(db, run, environment, suite, cases, {})
    except Exception:
        run.status = "error"
        from datetime import UTC, datetime

        run.finished_at = datetime.now(UTC)
        db.commit()
        db.refresh(run)

    return run
