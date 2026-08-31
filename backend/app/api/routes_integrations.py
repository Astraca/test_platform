"""Integration catalog routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.integration import (
    IntegrationConfigValidateRequest,
    IntegrationConfigValidateResponse,
    IntegrationRead,
)
from app.schemas.integration_config import (
    IntegrationConfigCreate,
    IntegrationConfigRead,
    IntegrationTemplateRead,
)
from app.services import integration_service, project_service

router = APIRouter(prefix="/api", tags=["integrations"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.get("/integrations", response_model=list[IntegrationRead])
def list_integrations() -> list[IntegrationRead]:
    """List copied legacy integrations and their declared actions."""

    return integration_service.list_catalog()


@router.get("/integrations/{integration_id}", response_model=IntegrationRead)
def get_integration(integration_id: str) -> IntegrationRead:
    """Get one integration catalog entry."""

    item = integration_service.get_catalog_entry(integration_id)
    if item is None:
        raise HTTPException(status_code=404, detail="集成不存在")
    return item


@router.post(
    "/integrations/{integration_id}/validate",
    response_model=IntegrationConfigValidateResponse,
)
def validate_integration_config(
    integration_id: str,
    payload: IntegrationConfigValidateRequest,
) -> IntegrationConfigValidateResponse:
    """Validate manually entered rows without executing a legacy script."""

    return integration_service.validate_config_draft(integration_id, payload.action, payload.rows)


@router.get(
    "/integrations/{integration_id}/templates",
    response_model=list[IntegrationTemplateRead],
)
def list_integration_templates(integration_id: str) -> list[IntegrationTemplateRead]:
    """List safe example templates from the copied integration directory."""
    try:
        return integration_service.list_templates(integration_id)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}/integration-configs",
    response_model=list[IntegrationConfigRead],
)
def list_project_integration_configs(project_id: int, db: DbSession) -> list[IntegrationConfigRead]:
    """List configurations saved for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return integration_service.list_project_configs(db, project_id)


@router.post(
    "/projects/{project_id}/integration-configs",
    response_model=IntegrationConfigRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project_integration_config(
    project_id: int, payload: IntegrationConfigCreate, db: DbSession
) -> IntegrationConfigRead:
    """Validate and save a manual or template-derived configuration."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        return integration_service.create_project_config(db, project_id, payload)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
