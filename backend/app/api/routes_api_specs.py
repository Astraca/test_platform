"""API specification routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.api_spec import ApiSpecImportRequest, ApiSpecImportResult, ApiSpecRead
from app.services import api_spec_service, project_service
from app.services.api_spec_service import ApiSpecParseError

router = APIRouter(prefix="/api", tags=["api-specs"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post(
    "/projects/{project_id}/api-specs/import",
    response_model=ApiSpecImportResult,
    status_code=status.HTTP_201_CREATED,
)
def import_api_spec(
    project_id: int, payload: ApiSpecImportRequest, db: DbSession
) -> ApiSpecImportResult:
    """Import an OpenAPI document and create endpoint assets."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    try:
        api_spec, endpoints = api_spec_service.import_api_spec(db, project_id, payload)
    except ApiSpecParseError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return ApiSpecImportResult(
        api_spec=ApiSpecRead.model_validate(api_spec),
        endpoint_count=len(endpoints),
    )


@router.get("/projects/{project_id}/api-specs", response_model=list[ApiSpecRead])
def list_api_specs(project_id: int, db: DbSession) -> list[ApiSpecRead]:
    """List imported API specifications for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return api_spec_service.list_api_specs(db, project_id)
