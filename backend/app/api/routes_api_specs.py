"""API specification routes."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.api_spec import (
    ApiSpecImportRequest,
    ApiSpecImportResult,
    ApiSpecPreviewResponse,
    ApiSpecRead,
    PreviewEndpoint,
)
from app.services import api_spec_service, openapi_parser_service, project_service
from app.services.openapi_parser_service import OpenApiParseError

router = APIRouter(prefix="/api", tags=["api-specs"])
DbSession = Annotated[Session, Depends(get_db_session)]

TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent / "app" / "assets" / "openapi_templates"


@router.get("/api-specs/templates")
def list_templates():
    """List available OpenAPI template files for download."""
    if not TEMPLATES_DIR.is_dir():
        return []
    result = []
    for f in sorted(TEMPLATES_DIR.iterdir()):
        if f.suffix in (".json", ".yaml", ".yml"):
            result.append({"name": f.name, "format": f.suffix.lstrip(".")})
    return result


@router.get("/api-specs/templates/{filename}")
def download_template(filename: str):
    """Download a specific template file."""
    filepath = TEMPLATES_DIR / filename
    if not filepath.is_file() or filepath.suffix not in (".json", ".yaml", ".yml"):
        raise HTTPException(status_code=404, detail="Template not found")
    content = filepath.read_text(encoding="utf-8")
    content_type = "application/json" if filepath.suffix == ".json" else "text/yaml"
    return Response(
        content=content,
        media_type=content_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.post(
    "/projects/{project_id}/api-specs/preview",
    response_model=ApiSpecPreviewResponse,
)
def preview_api_spec(
    project_id: int, payload: ApiSpecImportRequest, db: DbSession
) -> ApiSpecPreviewResponse:
    """Parse an OpenAPI document and return a preview without importing."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        doc = openapi_parser_service.parse_document(payload.raw_content, payload.spec_type)
        eps = openapi_parser_service.extract_endpoints(doc)
    except OpenApiParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return ApiSpecPreviewResponse(
        title=openapi_parser_service.get_doc_title(doc),
        version=openapi_parser_service.get_doc_version(doc),
        endpoint_count=len(eps),
        endpoints=[
            PreviewEndpoint(
                method=ep["method"],
                path=ep["path"],
                tags=ep.get("tags", []),
                summary=ep.get("summary"),
                description=ep.get("description"),
                operation_id=ep.get("operation_id"),
                request_schema=ep.get("request_schema", {}),
                response_schema=ep.get("response_schema", {}),
            )
            for ep in eps
        ],
    )


@router.post(
    "/projects/{project_id}/api-specs/import",
    response_model=ApiSpecImportResult,
    status_code=status.HTTP_201_CREATED,
)
def import_api_spec(
    project_id: int, payload: ApiSpecImportRequest, db: DbSession
) -> ApiSpecImportResult:
    """Import an OpenAPI document and create endpoint assets."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        api_spec, endpoints = api_spec_service.import_api_spec(db, project_id, payload)
    except OpenApiParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiSpecImportResult(
        api_spec=ApiSpecRead.model_validate(api_spec),
        endpoint_count=len(endpoints),
    )


@router.get("/projects/{project_id}/api-specs", response_model=list[ApiSpecRead])
def list_api_specs(project_id: int, db: DbSession) -> list[ApiSpecRead]:
    """List imported API specifications for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return api_spec_service.list_api_specs(db, project_id)
