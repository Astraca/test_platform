"""Report routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.report import ReportCreate, ReportRead
from app.services import report_service

router = APIRouter(prefix="/api", tags=["reports"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post(
    "/test-runs/{run_id}/reports",
    response_model=ReportRead,
    status_code=status.HTTP_201_CREATED,
)
def create_run_report(run_id: int, payload: ReportCreate, db: DbSession) -> ReportRead:
    """Generate a report for a test run."""
    from app.services.test_run_service import get_test_run

    run = get_test_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Test run not found")
    report = report_service.generate_report(
        db, run.project_id, run_id, payload
    )
    return ReportRead.model_validate(report)


@router.get("/reports/{report_id}", response_model=ReportRead)
def get_report(report_id: int, db: DbSession) -> ReportRead:
    """Get a report by id."""
    report = report_service.get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return ReportRead.model_validate(report)


@router.get("/reports/{report_id}/download", response_class=PlainTextResponse)
def download_report(report_id: int, db: DbSession):
    """Download a report as text."""
    report = report_service.get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return report.content
