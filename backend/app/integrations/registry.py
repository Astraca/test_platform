"""Load the read-only legacy integration catalog."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class IntegrationField(BaseModel):
    """A user-editable field exposed by an integration action."""

    name: str
    label: str
    type: str = "string"
    required: bool = False


class IntegrationAction(BaseModel):
    """A fixed, catalogued action that a trusted adapter may implement."""

    id: str
    name: str
    mode: str
    input_format: str = "json"
    fields: list[IntegrationField] = Field(default_factory=list)


class IntegrationManifest(BaseModel):
    """Metadata for one legacy automation integration."""

    id: str
    name: str
    version: str
    kind: str
    source_path: str
    copied_from: str
    description: str
    safety: str
    actions: list[IntegrationAction] = Field(default_factory=list)


class IntegrationCatalog(BaseModel):
    """Versioned integration catalog."""

    version: int = 1
    description: str = ""
    integrations: list[IntegrationManifest] = Field(default_factory=list)


def _catalog_path() -> Path:
    return Path(__file__).resolve().parents[3] / "integrations" / "registry.yaml"


@lru_cache(maxsize=1)
def load_catalog() -> IntegrationCatalog:
    """Load and validate the repository integration catalog."""

    path = _catalog_path()
    if not path.is_file():
        raise FileNotFoundError(f"Integration catalog not found: {path}")
    with path.open(encoding="utf-8") as stream:
        raw: dict[str, Any] = yaml.safe_load(stream) or {}
    return IntegrationCatalog.model_validate(raw)


def list_integrations() -> list[IntegrationManifest]:
    """Return all catalogued integrations in declaration order."""

    return load_catalog().integrations


def get_integration(integration_id: str) -> IntegrationManifest | None:
    """Return one integration by stable catalog id."""

    return next((item for item in list_integrations() if item.id == integration_id), None)


def get_action(manifest: IntegrationManifest, action_id: str) -> IntegrationAction | None:
    """Return one declared action from an integration."""

    return next((item for item in manifest.actions if item.id == action_id), None)
