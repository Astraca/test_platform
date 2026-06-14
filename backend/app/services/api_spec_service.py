"""API specification import logic — delegates parsing to openapi_parser_service."""

from __future__ import annotations

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.api_spec import ApiSpec
from app.models.endpoint import Endpoint
from app.schemas.api_spec import ApiSpecImportRequest
from app.schemas.endpoint import EndpointCreate
from app.services import endpoint_service, openapi_parser_service


def import_api_spec(
    db: Session, project_id: int, payload: ApiSpecImportRequest
) -> tuple[ApiSpec, list[Endpoint]]:
    """Import an API specification and create endpoint assets."""
    document = openapi_parser_service.parse_document(payload.raw_content, payload.spec_type)
    endpoints_data = openapi_parser_service.extract_endpoints(document)

    api_spec = ApiSpec(
        project_id=project_id,
        name=payload.name,
        spec_type=payload.spec_type,
        raw_content=payload.raw_content,
        content_hash=hashlib.sha256(payload.raw_content.encode("utf-8")).hexdigest(),
        version=payload.version or openapi_parser_service.get_doc_version(document),
    )
    db.add(api_spec)
    db.flush()

    endpoints = [
        endpoint_service.create_endpoint(
            db, project_id,
            EndpointCreate(
                method=ep["method"],
                path=ep["path"],
                summary=ep.get("summary"),
                description=ep.get("description"),
                tags=ep.get("tags", []),
                request_schema=ep.get("request_schema", {}),
                response_schema=ep.get("response_schema", {}),
                auth_required=ep.get("auth_required", False),
                enabled=True,
            ),
            api_spec_id=api_spec.id,
            commit=False,
        )
        for ep in endpoints_data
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
