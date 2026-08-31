"""Integration catalog and configuration-draft services."""

from __future__ import annotations

from typing import Any

from app.integrations.registry import get_action, get_integration, list_integrations
from app.schemas.integration import (
    IntegrationConfigValidateResponse,
    IntegrationRead,
)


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
