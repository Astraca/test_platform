"""Test suite business logic."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.test_case import TestCase
from app.models.test_suite import TestSuite, TestSuiteCase
from app.schemas.test_suite import (
    TestSuiteCaseAdd,
    TestSuiteCaseReorderItem,
    TestSuiteCreate,
    TestSuiteUpdate,
)


class TestCaseProjectMismatchError(ValueError):
    """Raised when a test case does not belong to a suite project."""


def create_test_suite(db: Session, project_id: int, payload: TestSuiteCreate) -> TestSuite:
    """Create a test suite."""
    suite = TestSuite(project_id=project_id, **payload.model_dump())
    db.add(suite)
    db.commit()
    db.refresh(suite)
    return suite


def list_test_suites(db: Session, project_id: int) -> list[TestSuite]:
    """List test suites for a project."""
    statement = select(TestSuite).where(TestSuite.project_id == project_id).order_by(TestSuite.id)
    return list(db.scalars(statement).unique().all())


def get_test_suite(db: Session, suite_id: int) -> TestSuite | None:
    """Return a test suite by id."""
    return db.get(TestSuite, suite_id)


def update_test_suite(db: Session, suite: TestSuite, payload: TestSuiteUpdate) -> TestSuite:
    """Update a test suite."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(suite, field, value)
    db.commit()
    db.refresh(suite)
    return suite


def delete_test_suite(db: Session, suite: TestSuite) -> None:
    """Delete a test suite."""
    db.delete(suite)
    db.commit()


def add_case_to_suite(db: Session, suite: TestSuite, payload: TestSuiteCaseAdd) -> TestSuite:
    """Add a test case to a suite."""
    validate_test_case(db, suite.project_id, payload.test_case_id)
    execution_order = payload.execution_order or next_execution_order(suite)
    existing = find_suite_case(suite, payload.test_case_id)
    if existing is not None:
        existing.execution_order = execution_order
        existing.enabled = payload.enabled
    else:
        suite.case_links.append(
            TestSuiteCase(
                test_case_id=payload.test_case_id,
                execution_order=execution_order,
                enabled=payload.enabled,
            )
        )
    db.commit()
    db.refresh(suite)
    return suite


def reorder_suite_cases(
    db: Session, suite: TestSuite, payloads: list[TestSuiteCaseReorderItem]
) -> TestSuite:
    """Reorder suite case associations."""
    links_by_case_id = {link.test_case_id: link for link in suite.case_links}
    for payload in payloads:
        link = links_by_case_id.get(payload.test_case_id)
        if link is None:
            raise TestCaseProjectMismatchError("Test case is not in suite")
        link.execution_order = payload.execution_order
        if payload.enabled is not None:
            link.enabled = payload.enabled
    db.commit()
    db.refresh(suite)
    return suite


def next_execution_order(suite: TestSuite) -> int:
    """Return the next suite execution order."""
    if not suite.case_links:
        return 1
    return max(link.execution_order for link in suite.case_links) + 1


def find_suite_case(suite: TestSuite, test_case_id: int) -> TestSuiteCase | None:
    """Find a suite case association by test case id."""
    for link in suite.case_links:
        if link.test_case_id == test_case_id:
            return link
    return None


def validate_test_case(db: Session, project_id: int, test_case_id: int) -> None:
    """Ensure a test case belongs to the project."""
    test_case = db.get(TestCase, test_case_id)
    if test_case is None or test_case.project_id != project_id:
        raise TestCaseProjectMismatchError("Test case not found for project")
