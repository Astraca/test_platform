"""Fixture business logic."""

from __future__ import annotations

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.fixture import Fixture
from app.schemas.fixture import FixtureCreate


def create_fixture(db: Session, project_id: int, payload: FixtureCreate) -> Fixture:
    """Create a fixture."""
    content_hash = None
    if payload.json_content:
        content_hash = hashlib.sha256(payload.json_content.encode()).hexdigest()

    fixture = Fixture(
        project_id=project_id,
        name=payload.name,
        fixture_type=payload.fixture_type,
        json_content=payload.json_content,
        content_hash=content_hash,
        description=payload.description,
    )
    db.add(fixture)
    db.commit()
    db.refresh(fixture)
    return fixture


def list_fixtures(db: Session, project_id: int) -> list[Fixture]:
    """List fixtures for a project."""
    return list(
        db.scalars(
            select(Fixture)
            .where(Fixture.project_id == project_id)
            .order_by(Fixture.id)
        ).all()
    )


def get_fixture(db: Session, fixture_id: int) -> Fixture | None:
    """Get a fixture by id."""
    return db.get(Fixture, fixture_id)


def delete_fixture(db: Session, fixture: Fixture) -> None:
    """Delete a fixture."""
    db.delete(fixture)
    db.commit()
