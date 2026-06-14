"""Endpoint routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.endpoint import EndpointCreate, EndpointRead, EndpointUpdate
from app.services import endpoint_service, project_service

router = APIRouter(prefix="/api", tags=["endpoints"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.get("/projects/{project_id}/endpoints", response_model=list[EndpointRead])
def list_endpoints(
    project_id: int,
    db: DbSession,
    method: str | None = None,
    tag: str | None = None,
    path: str | None = None,
    enabled: bool | None = None,
) -> list[EndpointRead]:
    """List endpoints for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return endpoint_service.list_endpoints(
        db,
        project_id,
        method=method,
        tag=tag,
        path_query=path,
        enabled=enabled,
    )


@router.get("/endpoints/{endpoint_id}", response_model=EndpointRead)
def get_endpoint(endpoint_id: int, db: DbSession) -> EndpointRead:
    """Get an endpoint."""
    endpoint = endpoint_service.get_endpoint(db, endpoint_id)
    if endpoint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Endpoint not found")
    return endpoint


@router.put("/endpoints/{endpoint_id}", response_model=EndpointRead)
def update_endpoint(endpoint_id: int, payload: EndpointUpdate, db: DbSession) -> EndpointRead:
    """Update an endpoint."""
    endpoint = endpoint_service.get_endpoint(db, endpoint_id)
    if endpoint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Endpoint not found")
    return endpoint_service.update_endpoint(db, endpoint, payload)


@router.post(
    "/projects/{project_id}/endpoints/manual",
    response_model=EndpointRead,
    status_code=status.HTTP_201_CREATED,
)
def create_manual_endpoint(project_id: int, payload: EndpointCreate, db: DbSession) -> EndpointRead:
    """Create a manual endpoint."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return endpoint_service.create_endpoint(db, project_id, payload)


@router.delete("/endpoints/{endpoint_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_endpoint(endpoint_id: int, db: DbSession) -> Response:
    """Delete an endpoint."""
    ep = endpoint_service.get_endpoint(db, endpoint_id)
    if ep is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Endpoint not found")
    db.delete(ep)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
