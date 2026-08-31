"""Integration catalog and configuration-draft services."""

from __future__ import annotations

import configparser
import csv
import io
import re
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.registry import get_action, get_integration, list_integrations
from app.models.ai_record import AiRecord
from app.models.integration_config import IntegrationConfig
from app.schemas.integration import (
    IntegrationConfigValidateResponse,
    IntegrationRead,
)
from app.schemas.integration_config import (
    IntegrationConfigCreate,
    IntegrationConfigUpdate,
    IntegrationTemplateGenerateRequest,
    IntegrationTemplateRead,
)

_SENSITIVE_KEY_MARKERS = ("password", "token", "secret", "api_key", "cookie")
_IDENTIFIER_RANGE = re.compile(
    r"(?P<start_prefix>[A-Za-z][A-Za-z0-9_-]*?)(?P<start>\d+)\s*(?:到|至|[-~])\s*"
    r"(?P<end_prefix>[A-Za-z][A-Za-z0-9_-]*?)(?P<end>\d+)",
    re.IGNORECASE,
)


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


def _rows_from_content(content: dict[str, object]) -> list[dict[str, Any]] | None:
    """Extract structured table rows when content represents a CSV-like template."""
    rows = content.get("rows")
    if rows is None:
        return None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("配置 rows 必须是对象数组")
    return [dict(row) for row in rows]


def _csv_columns(
    integration_id: str,
    action_id: str,
    rows: list[dict[str, Any]] | None,
    preferred: list[str] | None = None,
) -> list[str]:
    """Return a stable field order: catalogue fields first, then extra columns."""
    manifest = get_integration(integration_id)
    action = get_action(manifest, action_id) if manifest else None
    declared = [field.name for field in action.fields] if action else []
    columns = list(dict.fromkeys([*(preferred or []), *declared]))
    if rows:
        extras = sorted({str(key) for row in rows for key in row if str(key) not in columns})
        columns.extend(extras)
    return columns


def _validate_content(
    integration_id: str,
    action_id: str,
    content: dict[str, object],
    *,
    require_valid_rows: bool,
) -> list[dict[str, Any]] | None:
    """Validate safe content and return its rows when it is table-shaped."""
    manifest = get_integration(integration_id)
    if manifest is None:
        raise ValueError("集成不存在")
    action = get_action(manifest, action_id)
    if action is None:
        raise ValueError("集成未声明该动作")
    rows = _rows_from_content(content)
    if rows is not None:
        validation = validate_config_draft(integration_id, action_id, rows)
        if require_valid_rows and not validation.valid:
            raise ValueError("；".join(validation.errors))
    secret_field_names = {field.name for field in action.fields if field.type == "secret"}
    _reject_plaintext_secrets(content, secret_field_names)
    return rows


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
    if payload.source == "template" and not content:
        if not payload.template_path:
            raise ValueError("模板导入必须提供 template_path")
        template = _resolve_template(payload.integration_id, payload.template_path)
        content_format = _template_format(template)
        content = _parse_template(template, content_format)
    if content_format != "csv":
        raise ValueError("基本信息配置请使用运行配置接口；此处只保存 CSV 模板")
    rows = _validate_content(
        payload.integration_id,
        payload.action_id,
        content,
        require_valid_rows=payload.source not in {"ai_generated", "template"},
    )

    config = IntegrationConfig(
        project_id=project_id,
        integration_id=payload.integration_id,
        action_id=payload.action_id,
        name=payload.name,
        source=payload.source,
        content_format=content_format,
        template_path=payload.template_path,
        template_version=1,
        review_status="pending_review" if payload.source == "ai_generated" else "approved",
        csv_columns=_csv_columns(
            payload.integration_id,
            payload.action_id,
            rows,
            payload.csv_columns,
        ),
        content=content,
        description=payload.description,
    )
    db.add(config)
    db.commit()
    db.refresh(config)
    return config


def get_project_config(db: Session, config_id: int) -> IntegrationConfig | None:
    """Return one saved project template."""
    return db.get(IntegrationConfig, config_id)


def update_project_config(
    db: Session,
    config: IntegrationConfig,
    payload: IntegrationConfigUpdate,
) -> IntegrationConfig:
    """Update an editable table template and advance its version when content changes."""
    values = payload.model_dump(exclude_unset=True)
    content_changed = "content" in values
    content = dict(values.pop("content", config.content))
    review_status = values.get("review_status", config.review_status)
    rows = _validate_content(
        config.integration_id,
        config.action_id,
        content,
        require_valid_rows=review_status == "approved",
    )
    config.content = content
    if content_changed:
        config.template_version += 1
    if "csv_columns" in values:
        config.csv_columns = _csv_columns(
            config.integration_id,
            config.action_id,
            rows,
            values.pop("csv_columns"),
        )
    elif content_changed:
        config.csv_columns = _csv_columns(
            config.integration_id,
            config.action_id,
            rows,
            config.csv_columns,
        )
    for field, value in values.items():
        setattr(config, field, value)
    db.commit()
    db.refresh(config)
    return config


def delete_project_config(db: Session, config: IntegrationConfig) -> None:
    """Delete one project-owned table template."""
    db.delete(config)
    db.commit()


def _identifier_rows(
    prompt: str,
    default_values: dict[str, Any],
    field_names: list[str],
) -> list[dict[str, Any]]:
    """Create deterministic draft rows from a requested identifier range.

    This deliberately supports only an explicit range. It gives the operator a
    reviewable starting point without inferring departments, passwords, or other
    business data from a natural-language request.
    """
    matched = _IDENTIFIER_RANGE.search(prompt)
    if matched is None:
        raise ValueError("请在描述中提供编号范围，例如 qa1 到 qa20")
    start = int(matched.group("start"))
    end = int(matched.group("end"))
    if end < start:
        raise ValueError("编号范围的结束值不能小于开始值")
    if end - start + 1 > 200:
        raise ValueError("一次最多生成 200 行")
    prefix = matched.group("start_prefix")
    id_field = next((name for name in field_names if name not in default_values), None)
    if id_field is None:
        raise ValueError("请至少保留一个字段供编号范围生成")
    rows: list[dict[str, Any]] = []
    for number in range(start, end + 1):
        row = dict(default_values)
        row[id_field] = f"{prefix}{number}"
        rows.append(row)
    return rows


def generate_project_config_draft(
    db: Session,
    project_id: int,
    payload: IntegrationTemplateGenerateRequest,
) -> IntegrationConfig:
    """Create a non-executable AI batch draft and record its provenance."""
    manifest = get_integration(payload.integration_id)
    if manifest is None:
        raise ValueError("集成不存在")
    action = get_action(manifest, payload.action_id)
    if action is None:
        raise ValueError("集成未声明该动作")
    field_names = [field.name for field in action.fields]
    rows = _identifier_rows(payload.prompt, dict(payload.default_values), field_names)
    content: dict[str, object] = {"rows": rows}
    _validate_content(payload.integration_id, payload.action_id, content, require_valid_rows=False)

    config = IntegrationConfig(
        project_id=project_id,
        integration_id=payload.integration_id,
        action_id=payload.action_id,
        name=payload.name,
        source="ai_generated",
        content_format="csv",
        template_path=None,
        template_version=1,
        review_status="pending_review",
        csv_columns=_csv_columns(payload.integration_id, payload.action_id, rows),
        content=content,
        description=f"AI 草稿：{payload.prompt}",
    )
    db.add(config)
    db.flush()
    record = AiRecord(
        project_id=project_id,
        related_type="integration_config",
        related_id=config.id,
        task_type="generate_template_rows",
        input_context={
            "integration_id": payload.integration_id,
            "action_id": payload.action_id,
            "prompt": payload.prompt,
            "default_values": payload.default_values,
        },
        output_content=str(content),
        parsed_output={"row_count": len(rows), "csv_columns": config.csv_columns},
        review_status="pending_review",
    )
    db.add(record)
    db.commit()
    db.refresh(config)
    return config


def export_config_csv(config: IntegrationConfig) -> bytes:
    """Serialize a row template as UTF-8 with BOM for Excel compatibility."""
    rows = _rows_from_content(config.content)
    if rows is None:
        raise ValueError("此配置不是表格模板，无法导出 CSV")
    columns = config.csv_columns or _csv_columns(config.integration_id, config.action_id, rows)
    if not columns:
        raise ValueError("模板没有可导出的列")
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return ("\ufeff" + stream.getvalue()).encode("utf-8")


def csv_filename(name: str) -> str:
    """Return a conservative CSV filename for browser downloads."""
    normalized = re.sub(r'[^A-Za-z0-9_.-]+', "_", name).strip("._")
    return f"{normalized or 'template'}.csv"
