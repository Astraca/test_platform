"""Fixture routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.fixture import FixtureCreate, FixtureRead
from app.services import fixture_service, project_service

router = APIRouter(prefix="/api", tags=["fixtures"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post(
    "/projects/{project_id}/fixtures",
    response_model=FixtureRead,
    status_code=status.HTTP_201_CREATED,
)
def create_fixture(project_id: int, payload: FixtureCreate, db: DbSession) -> FixtureRead:
    """Create a fixture for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return FixtureRead.model_validate(
        fixture_service.create_fixture(db, project_id, payload)
    )


@router.get("/projects/{project_id}/fixtures", response_model=list[FixtureRead])
def list_fixtures(project_id: int, db: DbSession) -> list[FixtureRead]:
    """List fixtures for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return [
        FixtureRead.model_validate(f)
        for f in fixture_service.list_fixtures(db, project_id)
    ]


@router.get("/fixtures/{fixture_id}", response_model=FixtureRead)
def get_fixture(fixture_id: int, db: DbSession) -> FixtureRead:
    """Get a fixture by id."""
    fixture = fixture_service.get_fixture(db, fixture_id)
    if fixture is None:
        raise HTTPException(status_code=404, detail="Fixture not found")
    return FixtureRead.model_validate(fixture)


@router.delete("/fixtures/{fixture_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_fixture(fixture_id: int, db: DbSession) -> None:
    """Delete a fixture."""
    fixture = fixture_service.get_fixture(db, fixture_id)
    if fixture is None:
        raise HTTPException(status_code=404, detail="Fixture not found")
    fixture_service.delete_fixture(db, fixture)
