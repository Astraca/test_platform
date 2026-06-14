"""Project business logic."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.environment import Environment
from app.models.project import Project
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectNameAlreadyExistsError(ValueError):
    """Raised when a project name is already in use."""


def create_project(db: Session, payload: ProjectCreate) -> Project:
    """Create a project."""
    project = Project(**payload.model_dump())
    db.add(project)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ProjectNameAlreadyExistsError("Project name already exists") from exc
    db.refresh(project)
    return project


def list_projects(db: Session, skip: int = 0, limit: int = 100) -> list[Project]:
    """List projects."""
    statement = select(Project).order_by(Project.id).offset(skip).limit(limit)
    return list(db.scalars(statement).all())


def get_project(db: Session, project_id: int) -> Project | None:
    """Return a project by id."""
    return db.get(Project, project_id)


def update_project(db: Session, project: Project, payload: ProjectUpdate) -> Project:
    """Update a project."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ProjectNameAlreadyExistsError("Project name already exists") from exc
    db.refresh(project)
    return project


def delete_project(db: Session, project: Project) -> None:
    """Delete a project and its environments."""
    db.delete(project)
    db.commit()


def count_project_environments(db: Session, project_id: int) -> int:
    """Count environments for a project."""
    statement = (
        select(func.count()).select_from(Environment).where(Environment.project_id == project_id)
    )
    return db.scalar(statement) or 0
