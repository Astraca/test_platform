"""Business logic for integration runtime configuration files."""

from __future__ import annotations

import configparser
import re
import tomllib
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.registry import get_integration
from app.models.integration_runtime_config import IntegrationRuntimeConfig
from app.schemas.integration_runtime_config import (
    IntegrationRuntimeConfigCreate,
    IntegrationRuntimeConfigUpdate,
)

_SENSITIVE_MARKERS = ("password", "token", "secret", "api_key", "cookie")


def _parse_content(content: str, config_format: str) -> dict[str, Any]:
    """Parse a supported config format only to validate its structure."""
    if config_format == "ini":
        parser = configparser.ConfigParser(interpolation=None)
        parser.read_string(content)
        return {section: dict(parser.items(section)) for section in parser.sections()}
    if config_format == "dotenv":
        values: dict[str, str] = {}
        for line_number, raw_line in enumerate(content.splitlines(), start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].lstrip()
            key, separator, value = line.partition("=")
            if not separator or not key.strip():
                raise ValueError(f"第 {line_number} 行不是有效的 KEY=value 配置")
            values[key.strip()] = value.strip().strip('"').strip("'")
        return values
    if config_format == "yaml":
        parsed = yaml.safe_load(content)
        if not isinstance(parsed, dict):
            raise ValueError("YAML 根节点必须是对象")
        return parsed
    if config_format == "toml":
        return tomllib.loads(content)
    raise ValueError("不支持的配置格式")


def _is_secret_reference(value: object) -> bool:
    """Return whether a sensitive configuration value is a safe reference."""
    if not isinstance(value, str):
        return False
    text = value.strip()
    return (
        not text
        or text.startswith("secret://")
        or (text.startswith("${") and text.endswith("}"))
    )


def _reject_plaintext_secrets(value: object, key: str = "") -> None:
    """Prevent secrets from entering file-shaped project configuration."""
    if isinstance(value, dict):
        for child_key, child_value in value.items():
            _reject_plaintext_secrets(child_value, str(child_key))
        return
    if isinstance(value, list):
        for child_value in value:
            _reject_plaintext_secrets(child_value, key)
        return
    normalized = key.lower()
    if any(marker in normalized for marker in _SENSITIVE_MARKERS) and not _is_secret_reference(
        value
    ):
        raise ValueError(f"敏感字段 {key} 不允许保存明文，请使用 secret:// 或环境变量引用")


def _validate(integration_id: str, content: str, config_format: str) -> None:
    """Validate catalogue ownership, file syntax, and secret references."""
    if get_integration(integration_id) is None:
        raise ValueError("集成不存在")
    _reject_plaintext_secrets(_parse_content(content, config_format))


def list_runtime_configs(db: Session, project_id: int) -> list[IntegrationRuntimeConfig]:
    """List a project's non-tabular integration configurations."""
    statement = (
        select(IntegrationRuntimeConfig)
        .where(IntegrationRuntimeConfig.project_id == project_id)
        .order_by(IntegrationRuntimeConfig.updated_at.desc(), IntegrationRuntimeConfig.id.desc())
    )
    return list(db.scalars(statement).all())


def get_runtime_config(db: Session, config_id: int) -> IntegrationRuntimeConfig | None:
    """Return a runtime configuration by id."""
    return db.get(IntegrationRuntimeConfig, config_id)


def create_runtime_config(
    db: Session,
    project_id: int,
    payload: IntegrationRuntimeConfigCreate,
) -> IntegrationRuntimeConfig:
    """Validate and persist a file-shaped integration configuration."""
    _validate(payload.integration_id, payload.content, payload.config_format)
    config = IntegrationRuntimeConfig(project_id=project_id, **payload.model_dump())
    db.add(config)
    db.commit()
    db.refresh(config)
    return config


def update_runtime_config(
    db: Session,
    config: IntegrationRuntimeConfig,
    payload: IntegrationRuntimeConfigUpdate,
) -> IntegrationRuntimeConfig:
    """Validate and update one runtime configuration."""
    values = payload.model_dump(exclude_unset=True)
    content = values.get("content", config.content)
    config_format = values.get("config_format", config.config_format)
    _validate(config.integration_id, content, config_format)
    for field, value in values.items():
        setattr(config, field, value)
    db.commit()
    db.refresh(config)
    return config


def delete_runtime_config(db: Session, config: IntegrationRuntimeConfig) -> None:
    """Delete one runtime configuration."""
    db.delete(config)
    db.commit()


def filename(config: IntegrationRuntimeConfig) -> str:
    """Return a conservative filename matching the stored config format."""
    suffix = {"ini": "ini", "dotenv": "env", "yaml": "yaml", "toml": "toml"}[config.config_format]
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", config.name).strip("._") or "config"
    return f"{stem}.{suffix}"
