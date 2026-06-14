"""Test case routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.test_case import TestCaseCreate, TestCaseRead, TestCaseUpdate
from app.services import project_service, test_case_service
from app.services.test_case_service import EndpointProjectMismatchError

router = APIRouter(prefix="/api", tags=["test-cases"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post(
    "/projects/{project_id}/test-cases",
    response_model=TestCaseRead,
    status_code=status.HTTP_201_CREATED,
)
def create_test_case(
    project_id: int, payload: TestCaseCreate, db: DbSession
) -> TestCaseRead:
    """Create a test case."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    try:
        return test_case_service.create_test_case(db, project_id, payload)
    except EndpointProjectMismatchError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/projects/{project_id}/test-cases", response_model=list[TestCaseRead])
def list_test_cases(
    project_id: int,
    db: DbSession,
    status: str | None = None,
    source: str | None = None,
    case_type: str | None = None,
) -> list[TestCaseRead]:
    """List test cases for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return test_case_service.list_test_cases(
        db,
        project_id,
        status=status,
        source=source,
        case_type=case_type,
    )


@router.get("/test-cases/{case_id}", response_model=TestCaseRead)
def get_test_case(case_id: int, db: DbSession) -> TestCaseRead:
    """Get a test case."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    return test_case


@router.put("/test-cases/{case_id}", response_model=TestCaseRead)
def update_test_case(
    case_id: int, payload: TestCaseUpdate, db: DbSession
) -> TestCaseRead:
    """Update a test case."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    try:
        return test_case_service.update_test_case(db, test_case, payload)
    except EndpointProjectMismatchError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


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
    """Approve a test case."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    return test_case_service.approve_test_case(db, test_case)


@router.post("/test-cases/{case_id}/disable", response_model=TestCaseRead)
def disable_test_case(case_id: int, db: DbSession) -> TestCaseRead:
    """Disable a test case."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    return test_case_service.disable_test_case(db, test_case)


@router.post("/test-cases/{case_id}/duplicate", response_model=TestCaseRead)
def duplicate_test_case(case_id: int, db: DbSession) -> TestCaseRead:
    """Duplicate a test case."""
    test_case = test_case_service.get_test_case(db, case_id)
    if test_case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    return test_case_service.duplicate_test_case(db, test_case)
