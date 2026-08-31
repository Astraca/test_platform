"""Integration catalog and configuration-draft services."""

from __future__ import annotations

import configparser
import csv
import io
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.registry import get_action, get_integration, list_integrations
from app.models.integration_config import IntegrationConfig
from app.schemas.integration import (
    IntegrationConfigValidateResponse,
    IntegrationRead,
)
from app.schemas.integration_config import (
    IntegrationConfigCreate,
    IntegrationTemplateRead,
)

_SENSITIVE_KEY_MARKERS = ("password", "token", "secret", "api_key", "cookie")


def _is_secret_reference(value: object) -> bool:
    """Return whether a value is a non-sensitive placeholder/reference."""
    if not isinstance(value, str):
        return False
    stripped = value.strip()
    return (
        not stripped
        or stripped in {"CHANGE_ME", "changeme", "***"}
        or stripped.startswith("secret://")
        or (stripped.startswith("${") and stripped.endswith("}"))
    )


def _reject_plaintext_secrets(
    content: object,
    secret_field_names: set[str] | None = None,
) -> None:
    """Reject credentials before they can be persisted in JSON content."""
    secret_field_names = {name.lower() for name in (secret_field_names or set())}
    if isinstance(content, dict):
        for key, value in content.items():
            normalized_key = str(key).lower()
            is_sensitive = normalized_key in secret_field_names or any(
                marker in normalized_key for marker in _SENSITIVE_KEY_MARKERS
            )
            if is_sensitive and value is not None and not _is_secret_reference(value):
                raise ValueError(f"敏感字段 {key} 不允许保存明文，请改用 secret:// 或环境变量引用")
            _reject_plaintext_secrets(value, secret_field_names)
    elif isinstance(content, list):
        for item in content:
            _reject_plaintext_secrets(item, secret_field_names)


def list_catalog() -> list[IntegrationRead]:
    """Return catalog entries for the integration management UI."""

    return [IntegrationRead.model_validate(item.model_dump()) for item in list_integrations()]


def get_catalog_entry(integration_id: str) -> IntegrationRead | None:
    """Return one catalog entry or ``None`` when it is unknown."""

    item = get_integration(integration_id)
    return IntegrationRead.model_validate(item.model_dump()) if item else None


def validate_config_draft(
    integration_id: str,
    action_id: str,
    rows: list[dict[str, Any]],
) -> IntegrationConfigValidateResponse:
    """Validate user/AI-generated rows against the catalogued action fields.

    This endpoint deliberately performs no network or subprocess execution. Legacy
    adapters can consume the validated rows later in an isolated worker.
    """

    manifest = get_integration(integration_id)
    if manifest is None:
        return IntegrationConfigValidateResponse(
            integration_id=integration_id,
            action=action_id,
            valid=False,
            errors=["集成不存在"],
            row_count=len(rows),
        )
    action = get_action(manifest, action_id)
    if action is None:
        return IntegrationConfigValidateResponse(
            integration_id=integration_id,
            action=action_id,
            valid=False,
            errors=["集成未声明该动作"],
            row_count=len(rows),
        )

    errors: list[str] = []
    required_fields = [field for field in action.fields if field.required]
    for index, row in enumerate(rows, start=1):
        for field in required_fields:
            value = row.get(field.name)
            if value is None or (isinstance(value, str) and not value.strip()):
                errors.append(f"第 {index} 行缺少{field.label}")
                continue
            if field.type == "integer":
                try:
                    int(str(value))
                except (TypeError, ValueError):
                    errors.append(f"第 {index} 行{field.label}必须是整数")
        if len(errors) >= 50:
            errors.append("错误数量超过 50 条，已停止检查")
            break

    return IntegrationConfigValidateResponse(
        integration_id=integration_id,
        action=action_id,
        valid=not errors,
        errors=errors,
        row_count=len(rows),
    )


def _integration_root(integration_id: str) -> Path:
    """Return the repository-local directory for a catalogued integration."""
    manifest = get_integration(integration_id)
    if manifest is None:
        raise ValueError("集成不存在")
    root = Path(__file__).resolve().parents[3] / manifest.source_path
    if not root.is_dir():
        raise FileNotFoundError(f"集成目录不存在: {manifest.source_path}")
    return root


def _template_format(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".ini", ".cfg"} or path.name.endswith(".ini.example"):
        return "ini"
    if suffix == ".csv":
        return "csv"
    if suffix in {".yaml", ".yml"}:
        return "yaml"
    if suffix == ".json":
        return "json"
    return "text"


def _parse_template(path: Path, content_format: str) -> dict[str, object]:
    """Parse a safe, repository-local template into JSON-compatible content."""
    raw = path.read_text(encoding="utf-8")
    if len(raw.encode("utf-8")) > 512_000:
        raise ValueError("模板文件超过 512KB")
    if content_format == "csv":
        return {"rows": list(csv.DictReader(io.StringIO(raw)))}
    if content_format == "ini":
        parser = configparser.ConfigParser(interpolation=None)
        parser.read_string(raw)
        return {"sections": {section: dict(parser.items(section)) for section in parser.sections()}}
    return {"raw": raw}


def _resolve_template(integration_id: str, template_path: str) -> Path:
    root = _integration_root(integration_id).resolve()
    candidate = (root / template_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("模板路径不在集成目录内") from exc
    if not candidate.is_file():
        raise FileNotFoundError("模板不存在")
    if candidate.name.startswith("."):
        raise ValueError("不允许导入隐藏文件")
    return candidate


def list_templates(integration_id: str) -> list[IntegrationTemplateRead]:
    """List non-sensitive example templates shipped with an integration."""
    root = _integration_root(integration_id)
    templates: list[IntegrationTemplateRead] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name.startswith("."):
            continue
        relative = path.relative_to(root)
        if not (path.name.endswith(".example") or "examples" in relative.parts):
            continue
        content_format = _template_format(path)
        if content_format not in {"ini", "csv", "yaml", "json"}:
            continue
        templates.append(
            IntegrationTemplateRead(
                path=relative.as_posix(),
                name=path.name,
                content_format=content_format,
                content=_parse_template(path, content_format),
            )
        )
    return templates


def list_project_configs(db: Session, project_id: int) -> list[IntegrationConfig]:
    """Return saved configurations owned by a project."""
    statement = (
        select(IntegrationConfig)
        .where(IntegrationConfig.project_id == project_id)
        .order_by(IntegrationConfig.updated_at.desc(), IntegrationConfig.id.desc())
    )
    return list(db.scalars(statement).all())


def create_project_config(
    db: Session, project_id: int, payload: IntegrationConfigCreate
) -> IntegrationConfig:
    """Validate and persist a project integration configuration."""
    manifest = get_integration(payload.integration_id)
    if manifest is None:
        raise ValueError("集成不存在")
    action = get_action(manifest, payload.action_id)
    if action is None:
        raise ValueError("集成未声明该动作")

    content = dict(payload.content)
    content_format = payload.content_format
    secret_field_names = {field.name for field in action.fields if field.type == "secret"}
    if payload.source == "template":
        if not payload.template_path:
            raise ValueError("模板导入必须提供 template_path")
        template = _resolve_template(payload.integration_id, payload.template_path)
        content_format = _template_format(template)
        content = _parse_template(template, content_format)
    elif "rows" in content:
        rows = content["rows"]
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError("配置 rows 必须是对象数组")
        validation = validate_config_draft(payload.integration_id, payload.action_id, rows)
        if not validation.valid:
            raise ValueError("；".join(validation.errors))
    _reject_plaintext_secrets(content, secret_field_names)

    config = IntegrationConfig(
        project_id=project_id,
        integration_id=payload.integration_id,
        action_id=payload.action_id,
        name=payload.name,
        source=payload.source,
        content_format=content_format,
        template_path=payload.template_path,
        content=content,
        description=payload.description,
    )
    db.add(config)
    db.commit()
    db.refresh(config)
    return config
