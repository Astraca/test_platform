"""Environment business logic."""

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.masking import mask_mapping
from app.models.environment import Environment
from app.schemas.environment import EnvironmentCreate, EnvironmentRead, EnvironmentUpdate


def create_environment(db: Session, project_id: int, payload: EnvironmentCreate) -> Environment:
    """Create an environment for a project."""
    existing_count = count_environments(db, project_id)
    is_default = payload.is_default or existing_count == 0
    if is_default:
        clear_default_environment(db, project_id)

    environment = Environment(
        project_id=project_id,
        name=payload.name,
        base_url=payload.base_url,
        auth_type=payload.auth_type,
        auth_config_encrypted=mask_mapping(payload.auth_config),
        request_timeout_seconds=payload.request_timeout_seconds,
        variables=payload.variables,
        is_default=is_default,
    )
    db.add(environment)
    db.commit()
    db.refresh(environment)
    return environment


def list_environments(db: Session, project_id: int) -> list[Environment]:
    """List environments for a project."""
    statement = (
        select(Environment)
        .where(Environment.project_id == project_id)
        .order_by(Environment.id)
    )
    return list(db.scalars(statement).all())


def get_environment(db: Session, environment_id: int) -> Environment | None:
    """Return an environment by id."""
    return db.get(Environment, environment_id)


def update_environment(
    db: Session, environment: Environment, payload: EnvironmentUpdate
) -> Environment:
    """Update an environment."""
    values = payload.model_dump(exclude_unset=True)
    if values.pop("is_default", None) is True:
        clear_default_environment(db, environment.project_id)
        environment.is_default = True
    if "auth_config" in values:
        environment.auth_config_encrypted = mask_mapping(values.pop("auth_config") or {})
    for field, value in values.items():
        setattr(environment, field, value)
    db.commit()
    db.refresh(environment)
    return environment


def delete_environment(db: Session, environment: Environment) -> str | None:
    """Delete an environment. Returns the name of the new default if auto-promoted."""
    was_default = environment.is_default
    project_id = environment.project_id
    db.delete(environment)
    db.commit()

    if was_default:
        latest = db.scalars(
            select(Environment)
            .where(Environment.project_id == project_id)
            .order_by(Environment.created_at.desc())
            .limit(1)
        ).first()
        if latest:
            latest.is_default = True
            db.commit()
            return latest.name
    return None


def set_default_environment(db: Session, environment: Environment) -> Environment:
    """Mark an environment as the project default."""
    clear_default_environment(db, environment.project_id)
    environment.is_default = True
    db.commit()
    db.refresh(environment)
    return environment


def count_environments(db: Session, project_id: int) -> int:
    """Count environments for a project."""
    statement = (
        select(func.count()).select_from(Environment).where(Environment.project_id == project_id)
    )
    return db.scalar(statement) or 0


def clear_default_environment(db: Session, project_id: int) -> None:
    """Unset the default flag for all project environments."""
    statement = (
        update(Environment).where(Environment.project_id == project_id).values(is_default=False)
    )
    db.execute(statement)


def to_environment_read(environment: Environment) -> EnvironmentRead:
    """Build a response schema with masked auth configuration."""
    return EnvironmentRead(
        id=environment.id,
        project_id=environment.project_id,
        name=environment.name,
        base_url=environment.base_url,
        auth_type=environment.auth_type,
        request_timeout_seconds=environment.request_timeout_seconds,
        is_default=environment.is_default,
        auth_config_masked=mask_mapping(environment.auth_config_encrypted),
        variables=environment.variables,
        created_at=environment.created_at,
        updated_at=environment.updated_at,
    )
