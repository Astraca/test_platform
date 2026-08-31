"""Integration catalog routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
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
    IntegrationConfigUpdate,
    IntegrationTemplateGenerateRequest,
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


@router.put("/integration-configs/{config_id}", response_model=IntegrationConfigRead)
def update_project_integration_config(
    config_id: int, payload: IntegrationConfigUpdate, db: DbSession
) -> IntegrationConfigRead:
    """Update a project-owned table template."""
    config = integration_service.get_project_config(db, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="配置不存在")
    try:
        return integration_service.update_project_config(db, config, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/integration-configs/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project_integration_config(config_id: int, db: DbSession) -> None:
    """Delete one project-owned table template."""
    config = integration_service.get_project_config(db, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="配置不存在")
    integration_service.delete_project_config(db, config)


@router.get("/integration-configs/{config_id}/export.csv")
def export_project_integration_config(config_id: int, db: DbSession) -> Response:
    """Export a table template as UTF-8 CSV with a BOM for spreadsheet tools."""
    config = integration_service.get_project_config(db, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="配置不存在")
    try:
        csv_data = integration_service.export_config_csv(config)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    filename = integration_service.csv_filename(config.name)
    return Response(
        content=csv_data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/projects/{project_id}/integration-configs/ai-generate",
    response_model=IntegrationConfigRead,
    status_code=status.HTTP_201_CREATED,
)
def generate_project_integration_template(
    project_id: int, payload: IntegrationTemplateGenerateRequest, db: DbSession
) -> IntegrationConfigRead:
    """Generate a pending-review, non-executable batch template draft."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        return integration_service.generate_project_config_draft(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
