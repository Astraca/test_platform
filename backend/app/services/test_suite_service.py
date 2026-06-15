"""Test suite business logic."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.test_case import TestCase
from app.models.test_suite import TestSuite, TestSuiteCase
from app.schemas.test_suite import (
    TestSuiteCaseAdd,
    TestSuiteCaseReorderItem,
    TestSuiteCreate,
    TestSuiteListResponse,
    TestSuiteUpdate,
)


class TestCaseProjectMismatchError(ValueError):
    """Raised when a test case does not belong to a suite project."""


class DuplicateSuiteNameError(ValueError):
    """Raised when a suite name already exists in the project."""


class DuplicateCaseInSuiteError(ValueError):
    """Raised when a test case is already in the suite."""


class CaseNotApprovedError(ValueError):
    """Raised when trying to add a non-approved test case."""


def _check_name_unique(
    db: Session, project_id: int, name: str, exclude_id: int | None = None
) -> None:
    """Raise if the trimmed name already exists in the project."""
    trimmed = name.strip()
    stmt = select(TestSuite).where(
        TestSuite.project_id == project_id, TestSuite.name == trimmed
    )
    if exclude_id is not None:
        stmt = stmt.where(TestSuite.id != exclude_id)
    if db.scalars(stmt).first() is not None:
        raise DuplicateSuiteNameError("当前项目下已存在同名测试套件")


def create_test_suite(db: Session, project_id: int, payload: TestSuiteCreate) -> TestSuite:
    """Create a test suite."""
    _check_name_unique(db, project_id, payload.name)
    suite = TestSuite(project_id=project_id, **payload.model_dump())
    db.add(suite)
    db.commit()
    db.refresh(suite)
    return suite


def list_test_suites(
    db: Session,
    project_id: int,
    keyword: str | None = None,
    suite_type: str | None = None,
    status: str | None = None,
    source: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> TestSuiteListResponse:
    """List test suites with optional filters and pagination."""
    base = (
        select(TestSuite)
        .where(TestSuite.project_id == project_id)
        .options(selectinload(TestSuite.case_links))
    )

    if suite_type:
        base = base.where(TestSuite.suite_type == suite_type)
    if status:
        base = base.where(TestSuite.status == status)
    if source:
        base = base.where(TestSuite.source == source)
    if keyword:
        pattern = f"%{keyword}%"
        base = base.where(
            TestSuite.name.ilike(pattern) | TestSuite.description.ilike(pattern)
        )

    # Count
    count_stmt = select(func.count()).select_from(TestSuite).where(
        TestSuite.project_id == project_id
    )
    if suite_type:
        count_stmt = count_stmt.where(TestSuite.suite_type == suite_type)
    if status:
        count_stmt = count_stmt.where(TestSuite.status == status)
    if source:
        count_stmt = count_stmt.where(TestSuite.source == source)
    if keyword:
        count_stmt = count_stmt.where(
            TestSuite.name.ilike(pattern) | TestSuite.description.ilike(pattern)
        )
    total = db.scalar(count_stmt) or 0

    base = base.order_by(TestSuite.id.desc())

    if page is not None and page_size is not None:
        offset = (page - 1) * page_size
        base = base.offset(offset).limit(page_size)
        items = list(db.scalars(base).unique().all())
        return TestSuiteListResponse(
            items=items, total=total, page=page, page_size=page_size
        )

    items = list(db.scalars(base).unique().all())
    return TestSuiteListResponse(
        items=items, total=total, page=1, page_size=max(total, 1)
    )


def get_test_suite(db: Session, suite_id: int) -> TestSuite | None:
    """Return a test suite by id, with case links and test case details."""
    from sqlalchemy.orm import selectinload

    return db.scalars(
        select(TestSuite)
        .where(TestSuite.id == suite_id)
        .options(
            selectinload(TestSuite.case_links).selectinload(TestSuiteCase.test_case).selectinload(TestCase.endpoint),
        )
    ).unique().first()


def update_test_suite(db: Session, suite: TestSuite, payload: TestSuiteUpdate) -> TestSuite:
    """Update a test suite."""
    values = payload.model_dump(exclude_unset=True)
    if "name" in values:
        _check_name_unique(db, suite.project_id, values["name"], exclude_id=suite.id)
    for field, value in values.items():
        setattr(suite, field, value)
    db.commit()
    db.refresh(suite)
    return suite


def delete_test_suite(db: Session, suite: TestSuite) -> None:
    """Delete a test suite (only removes suite-case links, not test cases)."""
    db.delete(suite)
    db.commit()


def add_case_to_suite(db: Session, suite: TestSuite, payload: TestSuiteCaseAdd) -> TestSuite:
    """Add a test case to a suite (approved + same-project only)."""
    tc = _get_and_validate_case(db, suite.project_id, payload.test_case_id)

    if tc.status != "approved":
        raise CaseNotApprovedError("只有已审核通过的用例才能加入套件")
    if tc.status == "disabled":
        raise CaseNotApprovedError("已禁用的用例不能加入套件")

    existing = find_suite_case(suite, payload.test_case_id)
    if existing is not None:
        raise DuplicateCaseInSuiteError("该用例已在套件中")

    execution_order = payload.execution_order or next_execution_order(suite)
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


def remove_case_from_suite(
    db: Session, suite: TestSuite, test_case_id: int
) -> TestSuite:
    """Remove a test case from a suite."""
    link = find_suite_case(suite, test_case_id)
    if link is None:
        raise TestCaseProjectMismatchError("该用例不在套件中")
    db.delete(link)
    db.commit()
    db.refresh(suite)
    return suite


def enable_suite_case(db: Session, suite: TestSuite, test_case_id: int) -> TestSuite:
    """Enable a test case within a suite."""
    link = find_suite_case(suite, test_case_id)
    if link is None:
        raise TestCaseProjectMismatchError("该用例不在套件中")
    link.enabled = True
    db.commit()
    db.refresh(suite)
    return suite


def disable_suite_case(db: Session, suite: TestSuite, test_case_id: int) -> TestSuite:
    """Disable a test case within a suite (does not change TestCase status)."""
    link = find_suite_case(suite, test_case_id)
    if link is None:
        raise TestCaseProjectMismatchError("该用例不在套件中")
    link.enabled = False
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


def _get_and_validate_case(
    db: Session, project_id: int, test_case_id: int
) -> TestCase:
    """Ensure a test case belongs to the project."""
    test_case = db.get(TestCase, test_case_id)
    if test_case is None or test_case.project_id != project_id:
        raise TestCaseProjectMismatchError("Test case not found for project")
    return test_case
