"""Environment routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.environment import EnvironmentCreate, EnvironmentRead, EnvironmentUpdate
from app.services import environment_service, project_service

router = APIRouter(prefix="/api", tags=["environments"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post(
    "/projects/{project_id}/environments",
    response_model=EnvironmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_environment(
    project_id: int, payload: EnvironmentCreate, db: DbSession
) -> EnvironmentRead:
    """Create an environment for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    environment = environment_service.create_environment(db, project_id, payload)
    return environment_service.to_environment_read(environment)


@router.get("/projects/{project_id}/environments", response_model=list[EnvironmentRead])
def list_environments(project_id: int, db: DbSession) -> list[EnvironmentRead]:
    """List environments for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    environments = environment_service.list_environments(db, project_id)
    return [environment_service.to_environment_read(environment) for environment in environments]


@router.get("/environments/{environment_id}", response_model=EnvironmentRead)
def get_environment(environment_id: int, db: DbSession) -> EnvironmentRead:
    """Get an environment."""
    environment = environment_service.get_environment(db, environment_id)
    if environment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    return environment_service.to_environment_read(environment)


@router.put("/environments/{environment_id}", response_model=EnvironmentRead)
def update_environment(
    environment_id: int, payload: EnvironmentUpdate, db: DbSession
) -> EnvironmentRead:
    """Update an environment."""
    environment = environment_service.get_environment(db, environment_id)
    if environment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    updated = environment_service.update_environment(db, environment, payload)
    return environment_service.to_environment_read(updated)


@router.delete("/environments/{environment_id}")
def delete_environment(environment_id: int, db: DbSession) -> dict:
    """Delete an environment."""
    environment = environment_service.get_environment(db, environment_id)
    if environment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    new_default = environment_service.delete_environment(db, environment)
    if new_default:
        return {"deleted": environment.name, "new_default": new_default}
    return {"deleted": environment.name, "new_default": None}


@router.post("/environments/{environment_id}/set-default", response_model=EnvironmentRead)
def set_default_environment(environment_id: int, db: DbSession) -> EnvironmentRead:
    """Set an environment as the project default."""
    environment = environment_service.get_environment(db, environment_id)
    if environment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    updated = environment_service.set_default_environment(db, environment)
    return environment_service.to_environment_read(updated)
