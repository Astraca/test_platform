"""API schemas for legacy automation integrations."""

from pydantic import BaseModel, Field


class IntegrationFieldRead(BaseModel):
    """A catalogued input field."""

    name: str
    label: str
    type: str
    required: bool


class IntegrationActionRead(BaseModel):
    """A catalogued integration action."""

    id: str
    name: str
    mode: str
    input_format: str
    fields: list[IntegrationFieldRead] = Field(default_factory=list)


class IntegrationRead(BaseModel):
    """Integration metadata returned to the frontend."""

    id: str
    name: str
    version: str
    kind: str
    source_path: str
    description: str
    safety: str
    actions: list[IntegrationActionRead] = Field(default_factory=list)


class IntegrationConfigValidateRequest(BaseModel):
    """Validate a manually entered configuration without executing it."""

    action: str = Field(min_length=1, max_length=80)
    rows: list[dict[str, object]] = Field(default_factory=list, max_length=500)


class IntegrationConfigValidateResponse(BaseModel):
    """Structured validation result for a configuration draft."""

    integration_id: str
    action: str
    valid: bool
    errors: list[str] = Field(default_factory=list)
    row_count: int
