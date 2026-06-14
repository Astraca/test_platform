"""Endpoint business logic."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.endpoint import Endpoint
from app.schemas.endpoint import EndpointCreate, EndpointUpdate


def create_endpoint(
    db: Session,
    project_id: int,
    payload: EndpointCreate,
    api_spec_id: int | None = None,
    commit: bool = True,
) -> Endpoint:
    """Create an endpoint."""
    endpoint = Endpoint(
        project_id=project_id,
        api_spec_id=api_spec_id,
        **payload.model_dump(),
    )
    db.add(endpoint)
    if commit:
        db.commit()
        db.refresh(endpoint)
    else:
        db.flush()
    return endpoint


def list_endpoints(
    db: Session,
    project_id: int,
    method: str | None = None,
    tag: str | None = None,
    path_query: str | None = None,
    enabled: bool | None = None,
) -> list[Endpoint]:
    """List endpoints with optional filters."""
    statement = select(Endpoint).where(Endpoint.project_id == project_id)
    if method:
        statement = statement.where(Endpoint.method == method.upper())
    if path_query:
        statement = statement.where(Endpoint.path.contains(path_query))
    if enabled is not None:
        statement = statement.where(Endpoint.enabled == enabled)
    statement = statement.order_by(Endpoint.path, Endpoint.method)
    endpoints = list(db.scalars(statement).all())
    if tag:
        endpoints = [endpoint for endpoint in endpoints if tag in endpoint.tags]
    return endpoints


def get_endpoint(db: Session, endpoint_id: int) -> Endpoint | None:
    """Return an endpoint by id."""
    return db.get(Endpoint, endpoint_id)


def update_endpoint(db: Session, endpoint: Endpoint, payload: EndpointUpdate) -> Endpoint:
    """Update an endpoint."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(endpoint, field, value)
    db.commit()
    db.refresh(endpoint)
    return endpoint
