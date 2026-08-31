"""Business logic for project AI provider and prompt settings."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.ai_provider_config import AiProviderConfig
from app.schemas.ai_provider_config import AiProviderConfigCreate, AiProviderConfigUpdate


def _validate_config_values(values: dict[str, object]) -> None:
    """Validate references without ever accepting an API credential value."""
    credential_ref = values.get("credential_ref")
    if credential_ref is not None and credential_ref != "":
        if not isinstance(credential_ref, str) or not (
            credential_ref.startswith("secret://")
            or (credential_ref.startswith("${") and credential_ref.endswith("}"))
        ):
            raise ValueError("凭据只能保存 secret:// 或环境变量引用")


def list_provider_configs(db: Session, project_id: int) -> list[AiProviderConfig]:
    """List AI provider configurations for a project."""
    statement = (
        select(AiProviderConfig)
        .where(AiProviderConfig.project_id == project_id)
        .order_by(AiProviderConfig.is_default.desc(), AiProviderConfig.updated_at.desc())
    )
    return list(db.scalars(statement).all())


def get_provider_config(db: Session, config_id: int) -> AiProviderConfig | None:
    """Return an AI provider configuration by id."""
    return db.get(AiProviderConfig, config_id)


def create_provider_config(
    db: Session,
    project_id: int,
    payload: AiProviderConfigCreate,
) -> AiProviderConfig:
    """Create a provider configuration and manage the default flag."""
    values = payload.model_dump(mode="json")
    _validate_config_values(values)
    if values["is_default"] or not list_provider_configs(db, project_id):
        db.execute(
            update(AiProviderConfig)
            .where(AiProviderConfig.project_id == project_id)
            .values(is_default=False)
        )
        values["is_default"] = True
    config = AiProviderConfig(project_id=project_id, **values)
    db.add(config)
    db.commit()
    db.refresh(config)
    return config


def update_provider_config(
    db: Session,
    config: AiProviderConfig,
    payload: AiProviderConfigUpdate,
) -> AiProviderConfig:
    """Update a provider configuration and keep at most one default."""
    values = payload.model_dump(mode="json", exclude_unset=True)
    _validate_config_values(values)
    if values.get("is_default") is True:
        db.execute(
            update(AiProviderConfig)
            .where(AiProviderConfig.project_id == config.project_id)
            .values(is_default=False)
        )
    for field, value in values.items():
        setattr(config, field, value)
    db.commit()
    db.refresh(config)
    return config


def delete_provider_config(db: Session, config: AiProviderConfig) -> None:
    """Delete a provider config and promote the most recently updated survivor."""
    was_default = config.is_default
    project_id = config.project_id
    db.delete(config)
    db.commit()
    if was_default:
        next_config = db.scalars(
            select(AiProviderConfig)
            .where(AiProviderConfig.project_id == project_id)
            .order_by(AiProviderConfig.updated_at.desc())
            .limit(1)
        ).first()
        if next_config:
            next_config.is_default = True
            db.commit()
