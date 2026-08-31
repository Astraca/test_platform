"""Integration catalog routes."""

from fastapi import APIRouter, HTTPException

from app.schemas.integration import (
    IntegrationConfigValidateRequest,
    IntegrationConfigValidateResponse,
    IntegrationRead,
)
from app.services import integration_service

router = APIRouter(prefix="/api", tags=["integrations"])


@router.get("/integrations", response_model=list[IntegrationRead])
def list_integrations() -> list[IntegrationRead]:
    """List copied legacy integrations and their declared actions."""

    return integration_service.list_catalog()


@router.get("/integrations/{integration_id}", response_model=IntegrationRead)
def get_integration(integration_id: str) -> IntegrationRead:
    """Get one integration catalog entry."""

    item = integration_service.get_catalog_entry(integration_id)
    if item is None:
        raise HTTPException(status_code=404, detail="集成不存在")
    return item


@router.post(
    "/integrations/{integration_id}/validate",
    response_model=IntegrationConfigValidateResponse,
)
def validate_integration_config(
    integration_id: str,
    payload: IntegrationConfigValidateRequest,
) -> IntegrationConfigValidateResponse:
    """Validate manually entered rows without executing a legacy script."""

    return integration_service.validate_config_draft(integration_id, payload.action, payload.rows)
