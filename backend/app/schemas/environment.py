"""Environment request and response schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AuthType = Literal["none", "bearer_token", "api_key_header", "cookie", "basic_auth"]


class EnvironmentBase(BaseModel):
    """Shared environment fields."""

    name: str = Field(min_length=1, max_length=120)
    base_url: str = Field(min_length=1, max_length=500)
    auth_type: AuthType = "none"
    request_timeout_seconds: int = Field(default=30, ge=1, le=300)
    is_default: bool = False


class EnvironmentCreate(EnvironmentBase):
    """Payload for creating an environment."""

    auth_config: dict[str, str] = Field(default_factory=dict)
    variables: dict[str, str] = Field(default_factory=dict)


class EnvironmentUpdate(BaseModel):
    """Payload for updating an environment."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    base_url: str | None = Field(default=None, min_length=1, max_length=500)
    auth_type: AuthType | None = None
    auth_config: dict[str, str] | None = None
    variables: dict[str, str] | None = None
    request_timeout_seconds: int | None = Field(default=None, ge=1, le=300)
    is_default: bool | None = None


class EnvironmentRead(EnvironmentBase):
    """Environment response schema with masked auth configuration."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    auth_config_masked: dict[str, str]
    variables: dict[str, str]
    created_at: datetime
    updated_at: datetime
