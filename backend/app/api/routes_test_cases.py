"""Test case routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.test_case import (
    TestCaseCreate,
    TestCaseListResponse,
    TestCaseRead,
    TestCaseUpdate,
)
from app.schemas.test_run import TestRunCreate, TestRunRead
from app.services import environment_service, project_service, test_case_service
from app.services.test_case_service import (
    ApprovePreconditionError,
    DuplicateNameError,
    EndpointProjectMismatchError,
)
from app.services.test_run_service import (
    assemble_test_cases,
    create_test_run,
    execute_test_run,
)

router = APIRouter(prefix="/api", tags=["test-cases"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post(
    "/projects/{project_id}/test-cases",
    response_model=TestCaseRead,
    status_code=status.HTTP_201_CREATED,
)
def create_test_case(project_id: int, payload: TestCaseCreate, db: DbSession) -> TestCaseRead:
    """Create a test case."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    try:
        return test_case_service.create_test_case(db, project_id, payload)
    except EndpointProjectMismatchError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except DuplicateNameError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}/test-cases",
    response_model=TestCaseListResponse,
)
def list_test_cases(
    project_id: int,
    db: DbSession,
    status: str | None = None,
    source: str | None = None,
    case_type: str | None = None,
    priority: str | None = None,
    keyword: str | None = None,
    page: int | None = Query(default=None, ge=1),
    page_size: int | None = Query(default=None, ge=1, le=100),
) -> TestCaseListResponse:
    """List test cases for a project with optional filters and pagination."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return test_case_service.list_test_cases(
        db,
        project_id,
        status=status,
        source=source,
        case_type=case_type,
        priority=priority,
        keyword=keyword,
        page=page,
        page_size=page_size,
    )


@router.get("/test-cases/{case_id}", response_model=TestCaseRead)
def get_test_case(case_id: int, db: DbSession) -> TestCaseRead:
    """Get a test case."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    return test_case


@router.put("/test-cases/{case_id}", response_model=TestCaseRead)
def update_test_case(case_id: int, payload: TestCaseUpdate, db: DbSession) -> TestCaseRead:
    """Update a test case."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    try:
        return test_case_service.update_test_case(db, test_case, payload)
    except EndpointProjectMismatchError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except DuplicateNameError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.delete("/test-cases/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_case(case_id: int, db: DbSession) -> Response:
    """Delete a test case."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    test_case_service.delete_test_case(db, test_case)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/test-cases/{case_id}/approve", response_model=TestCaseRead)
def approve_test_case(case_id: int, db: DbSession) -> TestCaseRead:
    """Approve a test case (validates minimum conditions)."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    try:
        return test_case_service.approve_test_case(db, test_case)
    except ApprovePreconditionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/test-cases/{case_id}/return-to-draft", response_model=TestCaseRead)
def return_to_draft(case_id: int, db: DbSession) -> TestCaseRead:
    """Return a pending_review test case to draft."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    if test_case.status != "pending_review":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only pending_review cases can be returned to draft",
        )
    return test_case_service.return_to_draft(db, test_case)


@router.post("/test-cases/{case_id}/disable", response_model=TestCaseRead)
def disable_test_case(case_id: int, db: DbSession) -> TestCaseRead:
    """Disable a test case."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    return test_case_service.disable_test_case(db, test_case)


@router.post("/test-cases/{case_id}/enable", response_model=TestCaseRead)
def enable_test_case(case_id: int, db: DbSession) -> TestCaseRead:
    """Re-enable a disabled test case (back to draft)."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    if test_case.status != "disabled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only disabled cases can be enabled",
        )
    return test_case_service.enable_test_case(db, test_case)


@router.post("/test-cases/{case_id}/duplicate", response_model=TestCaseRead)
def duplicate_test_case(case_id: int, db: DbSession) -> TestCaseRead:
    """Duplicate a test case."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    return test_case_service.duplicate_test_case(db, test_case)


@router.post(
    "/test-cases/{case_id}/run",
    response_model=TestRunRead,
    status_code=status.HTTP_201_CREATED,
)
async def run_test_case(case_id: int, db: DbSession) -> TestRunRead:
    """Run a single test case immediately (approved only)."""
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.runner_ready:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="测试执行器尚未接入",
        )

    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")

    if test_case.status == "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="草稿用例未完成审核，不能执行",
        )
    if test_case.status == "pending_review":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="待审核用例不能执行，请先完成审核",
        )
    if test_case.status == "disabled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="已禁用用例不能执行",
        )

    # Reject execution when the bound endpoint is disabled
    if test_case.endpoint_id is not None and test_case.endpoint is not None:
        if not test_case.endpoint.enabled:
            ep = test_case.endpoint
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"关联的接口 {ep.method} {ep.path} 已禁用，不能执行",
            )

    # Find default environment
    envs = environment_service.list_environments(db, test_case.project_id)
    environment = next((e for e in envs if e.is_default), envs[0] if envs else None)
    if environment is None:
        raise HTTPException(status_code=400, detail="No environment configured for this project")

    run_payload = TestRunCreate(
        name=f"Run: {test_case.name}",
        trigger_type="manual",
        run_variables={},
        test_case_ids=[case_id],
    )
    run = create_test_run(db, test_case.project_id, run_payload, environment, None)

    cases = assemble_test_cases(db, None, [case_id])
    if not cases:
        raise HTTPException(status_code=400, detail="Test case has no executable steps")

    try:
        run = await execute_test_run(db, run, environment, None, cases, {})
    except Exception:
        run.status = "error"
        from datetime import UTC, datetime

        run.finished_at = datetime.now(UTC)
        db.commit()
        db.refresh(run)

    return run
