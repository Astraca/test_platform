"""Quality dashboard business logic."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.analyzers.quality_metric_analyzer import (
    compute_and_save_run_metrics,
    compute_project_overview,
    compute_quality_trend,
)
from app.schemas.quality import ProjectQualityOverview, QualityTrend


def get_project_overview(db: Session, project_id: int) -> ProjectQualityOverview:
    """Return the quality overview for a project."""
    return compute_project_overview(db, project_id)


def get_quality_trend(db: Session, project_id: int, limit: int = 10) -> QualityTrend:
    """Return the quality trend for a project."""
    points = compute_quality_trend(db, project_id, limit=limit)
    return QualityTrend(project_id=project_id, points=points)


def save_run_metrics(db: Session, project_id: int, run_id: int) -> int:
    """Compute and persist quality metrics for a completed run."""
    metrics = compute_and_save_run_metrics(db, project_id, run_id)
    return len(metrics)
