"""Project routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.project import ProjectCreate, ProjectOverview, ProjectRead, ProjectUpdate
from app.services import project_service
from app.services.project_service import ProjectNameAlreadyExistsError

router = APIRouter(prefix="/api", tags=["projects"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: DbSession) -> ProjectRead:
    """Create a project."""
    try:
        return project_service.create_project(db, payload)
    except ProjectNameAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/projects", response_model=list[ProjectRead])
def list_projects(db: DbSession, skip: int = 0, limit: int = 100) -> list[ProjectRead]:
    """List projects."""
    return project_service.list_projects(db, skip=skip, limit=limit)


@router.get("/projects/{project_id}", response_model=ProjectRead)
def get_project(project_id: int, db: DbSession) -> ProjectRead:
    """Get a project."""
    project = project_service.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.put("/projects/{project_id}", response_model=ProjectRead)
def update_project(project_id: int, payload: ProjectUpdate, db: DbSession) -> ProjectRead:
    """Update a project."""
    project = project_service.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    try:
        return project_service.update_project(db, project, payload)
    except ProjectNameAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: DbSession) -> Response:
    """Delete a project."""
    project = project_service.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    project_service.delete_project(db, project)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/projects/{project_id}/overview", response_model=ProjectOverview)
def get_project_overview(project_id: int, db: DbSession) -> ProjectOverview:
    """Get a minimal project overview."""
    project = project_service.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return ProjectOverview(
        project=ProjectRead.model_validate(project),
        environment_count=project_service.count_project_environments(db, project_id),
    )
