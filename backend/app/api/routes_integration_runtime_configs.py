"""Routes for file-shaped integration runtime configuration."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.integration_runtime_config import (
    IntegrationRuntimeConfigCreate,
    IntegrationRuntimeConfigRead,
    IntegrationRuntimeConfigUpdate,
)
from app.services import integration_runtime_config_service, project_service

router = APIRouter(prefix="/api", tags=["integration-runtime-configs"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.get(
    "/projects/{project_id}/integration-runtime-configs",
    response_model=list[IntegrationRuntimeConfigRead],
)
def list_runtime_configs(project_id: int, db: DbSession) -> list[IntegrationRuntimeConfigRead]:
    """List a project's file-shaped integration configs."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return integration_runtime_config_service.list_runtime_configs(db, project_id)


@router.post(
    "/projects/{project_id}/integration-runtime-configs",
    response_model=IntegrationRuntimeConfigRead,
    status_code=status.HTTP_201_CREATED,
)
def create_runtime_config(
    project_id: int,
    payload: IntegrationRuntimeConfigCreate,
    db: DbSession,
) -> IntegrationRuntimeConfigRead:
    """Create a validated runtime config without executing an integration."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        return integration_runtime_config_service.create_runtime_config(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put(
    "/integration-runtime-configs/{config_id}",
    response_model=IntegrationRuntimeConfigRead,
)
def update_runtime_config(
    config_id: int,
    payload: IntegrationRuntimeConfigUpdate,
    db: DbSession,
) -> IntegrationRuntimeConfigRead:
    """Update a runtime config."""
    config = integration_runtime_config_service.get_runtime_config(db, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="运行配置不存在")
    try:
        return integration_runtime_config_service.update_runtime_config(db, config, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/integration-runtime-configs/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_runtime_config(config_id: int, db: DbSession) -> None:
    """Delete a runtime config."""
    config = integration_runtime_config_service.get_runtime_config(db, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="运行配置不存在")
    integration_runtime_config_service.delete_runtime_config(db, config)


@router.get("/integration-runtime-configs/{config_id}/download")
def download_runtime_config(config_id: int, db: DbSession) -> Response:
    """Download the exact validated config-file content."""
    config = integration_runtime_config_service.get_runtime_config(db, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="运行配置不存在")
    return Response(
        content=config.content,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{integration_runtime_config_service.filename(config)}"'
            )
        },
    )
