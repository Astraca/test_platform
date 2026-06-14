"""Quality dashboard routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.quality import QualityTrend
from app.services import project_service, quality_service

router = APIRouter(prefix="/api", tags=["quality"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.get(
    "/projects/{project_id}/quality-trend",
    response_model=QualityTrend,
)
def get_quality_trend(
    project_id: int,
    db: DbSession,
    limit: int = 10,
) -> QualityTrend:
    """Get the quality trend over recent test runs."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return quality_service.get_quality_trend(db, project_id, limit=limit)
