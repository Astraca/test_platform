"""Test case business logic."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.endpoint import Endpoint
from app.models.test_case import TestCase, TestStep
from app.schemas.test_case import (
    TestCaseCreate,
    TestCaseListResponse,
    TestCaseUpdate,
    TestStepCreate,
)


class EndpointProjectMismatchError(ValueError):
    """Raised when an endpoint does not belong to the requested project."""


def create_test_case(db: Session, project_id: int, payload: TestCaseCreate) -> TestCase:
    """Create a test case with optional steps."""
    validate_endpoint(db, project_id, payload.endpoint_id)
    data = payload.model_dump(exclude={"steps"})
    test_case = TestCase(project_id=project_id, **data)
    test_case.steps = build_steps(payload.steps)
    db.add(test_case)
    db.commit()
    db.refresh(test_case)
    return test_case


def _base_query(project_id: int):
    """Return a base select statement with eager-loaded relationships."""
    return (
        select(TestCase)
        .where(TestCase.project_id == project_id)
        .options(selectinload(TestCase.endpoint), selectinload(TestCase.steps))
    )


def list_test_cases(
    db: Session,
    project_id: int,
    status: str | None = None,
    source: str | None = None,
    case_type: str | None = None,
    priority: str | None = None,
    keyword: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> TestCaseListResponse:
    """List test cases with optional filters and pagination."""
    statement = _base_query(project_id)

    if status:
        statement = statement.where(TestCase.status == status)
    if source:
        statement = statement.where(TestCase.source == source)
    if case_type:
        statement = statement.where(TestCase.case_type == case_type)
    if priority:
        statement = statement.where(TestCase.priority == priority)
    if keyword:
        pattern = f"%{keyword}%"
        statement = statement.where(
            TestCase.name.ilike(pattern) | TestCase.description.ilike(pattern)
        )

    # Count total before pagination
    count_stmt = select(func.count()).select_from(TestCase).where(
        TestCase.project_id == project_id
    )
    if status:
        count_stmt = count_stmt.where(TestCase.status == status)
    if source:
        count_stmt = count_stmt.where(TestCase.source == source)
    if case_type:
        count_stmt = count_stmt.where(TestCase.case_type == case_type)
    if priority:
        count_stmt = count_stmt.where(TestCase.priority == priority)
    if keyword:
        count_stmt = count_stmt.where(
            TestCase.name.ilike(pattern) | TestCase.description.ilike(pattern)
        )
    total = db.scalar(count_stmt) or 0

    statement = statement.order_by(TestCase.id.desc())

    if page is not None and page_size is not None:
        offset = (page - 1) * page_size
        statement = statement.offset(offset).limit(page_size)
        items = list(db.scalars(statement).unique().all())
        return TestCaseListResponse(
            items=items, total=total, page=page, page_size=page_size
        )

    items = list(db.scalars(statement).unique().all())
    return TestCaseListResponse(
        items=items, total=total, page=1, page_size=max(total, 1)
    )


def get_test_case(db: Session, case_id: int) -> TestCase | None:
    """Return a test case by id."""
    return db.get(TestCase, case_id)


def update_test_case(db: Session, test_case: TestCase, payload: TestCaseUpdate) -> TestCase:
    """Update a test case and optionally replace its steps."""
    values = payload.model_dump(exclude_unset=True, exclude={"steps"})
    if "endpoint_id" in values:
        validate_endpoint(db, test_case.project_id, values["endpoint_id"])
    for field, value in values.items():
        setattr(test_case, field, value)
    if payload.steps is not None:
        test_case.steps = build_steps(payload.steps)
    db.commit()
    db.refresh(test_case)
    return test_case


def delete_test_case(db: Session, test_case: TestCase) -> None:
    """Delete a test case."""
    db.delete(test_case)
    db.commit()


def approve_test_case(db: Session, test_case: TestCase) -> TestCase:
    """Approve a test case."""
    test_case.status = "approved"
    db.commit()
    db.refresh(test_case)
    return test_case


def return_to_draft(db: Session, test_case: TestCase) -> TestCase:
    """Return a pending_review test case to draft."""
    test_case.status = "draft"
    db.commit()
    db.refresh(test_case)
    return test_case


def disable_test_case(db: Session, test_case: TestCase) -> TestCase:
    """Disable a test case."""
    test_case.status = "disabled"
    db.commit()
    db.refresh(test_case)
    return test_case


def enable_test_case(db: Session, test_case: TestCase) -> TestCase:
    """Re-enable a disabled test case (back to draft)."""
    test_case.status = "draft"
    db.commit()
    db.refresh(test_case)
    return test_case


def duplicate_test_case(db: Session, test_case: TestCase) -> TestCase:
    """Duplicate a test case and its steps."""
    duplicated = TestCase(
        project_id=test_case.project_id,
        endpoint_id=test_case.endpoint_id,
        name=f"{test_case.name} 副本",
        description=test_case.description,
        case_type=test_case.case_type,
        priority=test_case.priority,
        source="manual",
        status="draft",
        tags=list(test_case.tags),
        preconditions=dict(test_case.preconditions),
    )
    duplicated.steps = [
        TestStep(
            step_order=step.step_order,
            name=step.name,
            method=step.method,
            path=step.path,
            headers=dict(step.headers),
            query_params=dict(step.query_params),
            request_body=dict(step.request_body),
            form_data=dict(step.form_data),
            file_refs=dict(step.file_refs),
            assertions=list(step.assertions),
            extractors=list(step.extractors),
            continue_on_failure=step.continue_on_failure,
            timeout_seconds=step.timeout_seconds,
        )
        for step in test_case.steps
    ]
    db.add(duplicated)
    db.commit()
    db.refresh(duplicated)
    return duplicated


def build_steps(payloads: list[TestStepCreate]) -> list[TestStep]:
    """Build ORM steps from schema payloads."""
    return [
        TestStep(**payload.model_dump())
        for payload in sorted(payloads, key=lambda item: item.step_order)
    ]


def validate_endpoint(db: Session, project_id: int, endpoint_id: int | None) -> None:
    """Ensure an optional endpoint belongs to the project."""
    if endpoint_id is None:
        return
    endpoint = db.get(Endpoint, endpoint_id)
    if endpoint is None or endpoint.project_id != project_id:
        raise EndpointProjectMismatchError("Endpoint not found for project")
