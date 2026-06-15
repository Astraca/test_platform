"""Quality metric analyzer — computes aggregated metrics from test data."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.quality_metric import QualityMetric
from app.models.test_result import TestResult
from app.models.test_run import TestRun
from app.schemas.quality import ProjectQualityOverview, QualityTrendPoint


def compute_project_overview(db: Session, project_id: int) -> ProjectQualityOverview:
    """Compute the quality overview for a project."""
    from app.models.endpoint import Endpoint
    from app.models.project import Project as ProjectModel
    from app.models.test_case import TestCase

    project = db.get(ProjectModel, project_id)
    project_name = project.name if project else ""

    # Test case counts
    total_cases = (
        db.scalar(
            select(func.count()).select_from(TestCase).where(TestCase.project_id == project_id)
        )
        or 0
    )
    approved_cases = (
        db.scalar(
            select(func.count())
            .select_from(TestCase)
            .where(TestCase.project_id == project_id, TestCase.status == "approved")
        )
        or 0
    )

    # Test run stats
    run_count = (
        db.scalar(select(func.count()).select_from(TestRun).where(TestRun.project_id == project_id))
        or 0
    )

    last_run = db.scalars(
        select(TestRun).where(TestRun.project_id == project_id).order_by(TestRun.id.desc()).limit(1)
    ).first()

    # Aggregate result stats from the last run
    pass_rate = None
    fail_rate = None
    avg_response_time = None
    p95_response_time = None
    assertion_counts = (0, 0)

    if last_run and last_run.total_count > 0:
        pass_rate = last_run.passed_count / last_run.total_count if last_run.total_count else None
        fail_rate = last_run.failed_count / last_run.total_count if last_run.total_count else None

        # Response time stats from results in the last run
        results = db.scalars(select(TestResult).where(TestResult.test_run_id == last_run.id)).all()

        response_times = sorted(
            [r.response_time_ms for r in results if r.response_time_ms is not None]
        )
        if response_times:
            avg_response_time = sum(response_times) / len(response_times)
            idx = int(len(response_times) * 0.95)
            p95_response_time = response_times[min(idx, len(response_times) - 1)]

        # Slow endpoint count (response_time > 1000ms)
        slow_count = sum(1 for t in response_times if t > 1000)

        # Assertion stats
        total_assertions = sum(len(r.assertion_results) for r in results)
        passed_assertions = sum(
            sum(1 for a in r.assertion_results if a.get("passed")) for r in results
        )
        assertion_counts = (total_assertions, passed_assertions)
    else:
        slow_count = 0

    # Endpoint coverage
    total_endpoints = (
        db.scalar(
            select(func.count())
            .select_from(Endpoint)
            .where(Endpoint.project_id == project_id, Endpoint.enabled.is_(True))
        )
        or 0
    )

    endpoints_with_tests = (
        db.scalar(
            select(func.count(func.distinct(TestCase.endpoint_id)))
            .select_from(TestCase)
            .join(Endpoint, TestCase.endpoint_id == Endpoint.id)
            .where(
                TestCase.project_id == project_id,
                TestCase.endpoint_id.isnot(None),
                Endpoint.enabled.is_(True),
            )
        )
        or 0
    )

    endpoint_coverage = endpoints_with_tests / total_endpoints if total_endpoints > 0 else None

    assertion_pass_rate = (
        assertion_counts[1] / assertion_counts[0] if assertion_counts[0] > 0 else None
    )

    return ProjectQualityOverview(
        project_id=project_id,
        project_name=project_name,
        total_test_cases=total_cases,
        approved_test_cases=approved_cases,
        total_test_runs=run_count,
        last_run_id=last_run.id if last_run else None,
        last_run_status=last_run.status if last_run else None,
        pass_rate=pass_rate,
        fail_rate=fail_rate,
        endpoint_count=total_endpoints,
        endpoints_with_tests=endpoints_with_tests,
        endpoint_coverage=endpoint_coverage,
        avg_response_time_ms=round(avg_response_time, 1) if avg_response_time else None,
        p95_response_time_ms=round(p95_response_time, 1) if p95_response_time else None,
        slow_endpoint_count=slow_count,
        total_assertions=assertion_counts[0],
        passed_assertions=assertion_counts[1],
        assertion_pass_rate=(
            round(assertion_pass_rate, 4) if assertion_pass_rate is not None else None
        ),
    )


def compute_quality_trend(db: Session, project_id: int, limit: int = 10) -> list[QualityTrendPoint]:
    """Compute the quality trend over recent test runs."""
    runs = db.scalars(
        select(TestRun)
        .where(TestRun.project_id == project_id, TestRun.status.in_(("passed", "failed")))
        .order_by(TestRun.id.desc())
        .limit(limit)
    ).all()

    points: list[QualityTrendPoint] = []
    for run in reversed(runs):
        pass_rate_val = None
        if run.total_count > 0:
            pass_rate_val = round(run.passed_count / run.total_count, 4)
        points.append(
            QualityTrendPoint(
                run_id=run.id,
                run_name=run.name,
                started_at=run.started_at,
                pass_rate=pass_rate_val,
                total_count=run.total_count,
                passed_count=run.passed_count,
                failed_count=run.failed_count,
            )
        )
    return points


def save_metric(
    db: Session,
    project_id: int,
    test_run_id: int | None,
    metric_name: str,
    metric_value: float,
    metric_unit: str | None = None,
    dimension: str | None = None,
) -> QualityMetric:
    """Persist a quality metric record."""
    metric = QualityMetric(
        project_id=project_id,
        test_run_id=test_run_id,
        metric_name=metric_name,
        metric_value=metric_value,
        metric_unit=metric_unit,
        dimension=dimension,
    )
    db.add(metric)
    db.commit()
    return metric


def compute_and_save_run_metrics(db: Session, project_id: int, run_id: int) -> list[QualityMetric]:
    """Compute and save quality metrics for a completed test run."""
    run = db.get(TestRun, run_id)
    if run is None:
        return []

    results = db.scalars(select(TestResult).where(TestResult.test_run_id == run_id)).all()

    metrics: list[QualityMetric] = []

    # Pass rate
    if run.total_count > 0:
        metrics.append(
            save_metric(
                db,
                project_id,
                run_id,
                "pass_rate",
                run.passed_count / run.total_count,
                metric_unit="ratio",
                dimension="run",
            )
        )

    # Average response time
    response_times = [r.response_time_ms for r in results if r.response_time_ms is not None]
    if response_times:
        metrics.append(
            save_metric(
                db,
                project_id,
                run_id,
                "avg_response_time",
                round(sum(response_times) / len(response_times), 2),
                metric_unit="ms",
                dimension="run",
            )
        )
        idx = int(len(response_times) * 0.95)
        p95 = response_times[min(idx, len(response_times) - 1)]
        metrics.append(
            save_metric(
                db,
                project_id,
                run_id,
                "p95_response_time",
                p95,
                metric_unit="ms",
                dimension="run",
            )
        )

    return metrics
