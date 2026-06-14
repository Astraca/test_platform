"""API specification import logic."""

import hashlib
import json
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.api_spec import ApiSpec
from app.models.endpoint import Endpoint
from app.schemas.api_spec import ApiSpecImportRequest
from app.schemas.endpoint import EndpointCreate
from app.services import endpoint_service

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}


class ApiSpecParseError(ValueError):
    """Raised when an API specification cannot be parsed."""


def import_api_spec(
    db: Session, project_id: int, payload: ApiSpecImportRequest
) -> tuple[ApiSpec, list[Endpoint]]:
    """Import an API specification and create endpoint assets."""
    document = parse_api_document(payload.raw_content, payload.spec_type)
    api_spec = ApiSpec(
        project_id=project_id,
        name=payload.name,
        spec_type=payload.spec_type,
        raw_content=payload.raw_content,
        content_hash=hashlib.sha256(payload.raw_content.encode("utf-8")).hexdigest(),
        version=payload.version or read_document_version(document),
    )
    db.add(api_spec)
    db.flush()

    endpoints = [
        endpoint_service.create_endpoint(
            db,
            project_id,
            endpoint_payload,
            api_spec_id=api_spec.id,
            commit=False,
        )
        for endpoint_payload in extract_endpoint_payloads(document)
    ]
    db.commit()
    db.refresh(api_spec)
    for endpoint in endpoints:
        db.refresh(endpoint)
    return api_spec, endpoints


def list_api_specs(db: Session, project_id: int) -> list[ApiSpec]:
    """List imported API specifications for a project."""
    statement = select(ApiSpec).where(ApiSpec.project_id == project_id).order_by(ApiSpec.id)
    return list(db.scalars(statement).all())


def parse_api_document(raw_content: str, spec_type: str) -> dict[str, Any]:
    """Parse OpenAPI JSON or YAML content."""
    if spec_type == "manual":
        raise ApiSpecParseError("Manual specs cannot be imported as OpenAPI documents")
    try:
        if spec_type == "openapi_json":
            document = json.loads(raw_content)
        elif spec_type == "openapi_yaml":
            document = yaml.safe_load(raw_content)
        else:
            raise ApiSpecParseError("Unsupported API spec type")
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise ApiSpecParseError("API spec content is not valid JSON or YAML") from exc
    if not isinstance(document, dict):
        raise ApiSpecParseError("API spec root must be an object")
    if not isinstance(document.get("paths"), dict):
        raise ApiSpecParseError("OpenAPI document must contain a paths object")
    return document


def read_document_version(document: dict[str, Any]) -> str | None:
    """Read a version string from an OpenAPI document."""
    info = document.get("info")
    if isinstance(info, dict):
        version = info.get("version")
        if isinstance(version, str):
            return version
    return None


def extract_endpoint_payloads(document: dict[str, Any]) -> list[EndpointCreate]:
    """Extract endpoint creation payloads from an OpenAPI document."""
    paths = document["paths"]
    root_security = document.get("security")
    endpoints: list[EndpointCreate] = []
    for path, path_item in paths.items():
        if not isinstance(path, str) or not isinstance(path_item, dict):
            continue
        path_parameters = path_item.get("parameters", [])
        for method, operation in path_item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            endpoints.append(
                EndpointCreate(
                    method=method.upper(),
                    path=path,
                    summary=operation.get("summary"),
                    description=operation.get("description"),
                    tags=read_tags(operation),
                    request_schema=build_request_schema(operation, path_parameters),
                    response_schema=read_mapping(operation.get("responses")),
                    auth_required=operation_requires_auth(operation, root_security),
                    enabled=True,
                )
            )
    return endpoints


def read_tags(operation: dict[str, Any]) -> list[str]:
    """Read operation tags."""
    tags = operation.get("tags")
    if not isinstance(tags, list):
        return []
    return [tag for tag in tags if isinstance(tag, str)]


def read_mapping(value: Any) -> dict[str, Any]:
    """Return a mapping value or an empty mapping."""
    return value if isinstance(value, dict) else {}


def build_request_schema(
    operation: dict[str, Any], path_parameters: Any
) -> dict[str, Any]:
    """Build a compact request schema snapshot from an operation."""
    parameters: list[Any] = []
    if isinstance(path_parameters, list):
        parameters.extend(path_parameters)
    operation_parameters = operation.get("parameters")
    if isinstance(operation_parameters, list):
        parameters.extend(operation_parameters)
    request_schema: dict[str, Any] = {}
    if parameters:
        request_schema["parameters"] = parameters
    request_body = operation.get("requestBody")
    if isinstance(request_body, dict):
        request_schema["requestBody"] = request_body
    return request_schema


def operation_requires_auth(operation: dict[str, Any], root_security: Any) -> bool:
    """Return whether an operation requires authentication."""
    if "security" in operation:
        security = operation["security"]
        return isinstance(security, list) and len(security) > 0
    return isinstance(root_security, list) and len(root_security) > 0
