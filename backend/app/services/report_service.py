"""Report generation business logic."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.report import Report
from app.models.test_result import TestResult
from app.models.test_run import TestRun
from app.schemas.report import ReportCreate


def generate_report(
    db: Session, project_id: int, test_run_id: int | None, payload: ReportCreate
) -> Report:
    """Generate a report for a test run or project."""
    title = payload.title or f"{payload.report_type} report"

    if test_run_id and payload.report_type == "test_run":
        content = _build_run_report(db, test_run_id)
    elif payload.report_type == "project_summary":
        content = _build_project_summary(db, project_id)
    else:
        content = json.dumps({"report_type": payload.report_type, "project_id": project_id})

    report = Report(
        project_id=project_id,
        test_run_id=test_run_id,
        report_type=payload.report_type,
        title=title,
        content=json.dumps(content, default=str),
        format="json",
        generated_at=datetime.now(UTC),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def list_reports(db: Session, project_id: int) -> list[Report]:
    """List reports for a project."""
    return list(
        db.scalars(
            select(Report)
            .where(Report.project_id == project_id)
            .order_by(Report.id.desc())
        ).all()
    )


def get_report(db: Session, report_id: int) -> Report | None:
    """Get a report by id."""
    return db.get(Report, report_id)


def _build_run_report(db: Session, run_id: int) -> dict:
    """Build a structured test run report."""
    run = db.get(TestRun, run_id)
    if run is None:
        return {"error": "Run not found"}

    results = list(
        db.scalars(
            select(TestResult).where(TestResult.test_run_id == run_id)
        ).all()
    )

    return {
        "run_id": run.id,
        "name": run.name,
        "status": run.status,
        "started_at": str(run.started_at) if run.started_at else None,
        "finished_at": str(run.finished_at) if run.finished_at else None,
        "total": run.total_count,
        "passed": run.passed_count,
        "failed": run.failed_count,
        "skipped": run.skipped_count,
        "errors": run.error_count,
        "pass_rate": (
            round(run.passed_count / run.total_count, 4)
            if run.total_count > 0
            else None
        ),
        "results": [
            {
                "test_case_id": r.test_case_id,
                "status": r.status,
                "response_status_code": r.response_status_code,
                "response_time_ms": r.response_time_ms,
                "error_message": r.error_message,
            }
            for r in results
        ],
    }


def _build_project_summary(db: Session, project_id: int) -> dict:
    """Build a project-level summary report."""
    from sqlalchemy import func as sqlfunc
    total_runs = db.scalar(
        select(sqlfunc.count())
        .select_from(TestRun)
        .where(TestRun.project_id == project_id)
    ) or 0
    return {
        "project_id": project_id,
        "total_test_runs": total_runs,
    }
