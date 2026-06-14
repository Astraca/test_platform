"""API specification routes."""

import json
from pathlib import Path
from typing import Annotated

import yaml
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
from app.services import (
    api_spec_service,
    environment_service,
    openapi_parser_service,
    project_service,
)
from app.services.openapi_parser_service import OpenApiParseError

router = APIRouter(prefix="/api", tags=["api-specs"])
DbSession = Annotated[Session, Depends(get_db_session)]

_BASE = Path(__file__).resolve().parent.parent.parent
TEMPLATES_DIR = _BASE / "app" / "assets" / "openapi_templates"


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


@router.get("/projects/{project_id}/api-specs/template/{format}")
def dynamic_template(project_id: int, format: str, db: DbSession):
    """Generate a template pre-filled with project name and default environment."""
    if format not in ("json", "yaml"):
        raise HTTPException(status_code=400, detail="Format must be json or yaml")

    project = project_service.get_project(db, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    # Find default environment
    envs = environment_service.list_environments(db, project_id)
    default_env = next((e for e in envs if e.is_default), envs[0] if envs else None)
    base_url = default_env.base_url if default_env else "http://localhost:8000"

    doc = {
        "openapi": "3.0.3",
        "info": {
            "title": f"{project.name} API",
            "description": project.description or f"{project.name} 接口文档",
            "version": "1.0.0",
        },
        "servers": [{"url": base_url, "description": "默认测试环境"}],
        "tags": [{"name": "示例", "description": "示例接口"}],
        "paths": {
            "/api/example": {
                "get": {
                    "tags": ["示例"],
                    "summary": "示例接口",
                    "operationId": "getExample",
                    "responses": {
                        "200": {
                            "description": "成功",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "success": {"type": "boolean", "example": True},
                                            "data": {"type": "object"},
                                        },
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    }

    from urllib.parse import quote

    safe_name = project.name.encode("ascii", "ignore").decode("ascii") or "api"
    if format == "json":
        content = json.dumps(doc, indent=2, ensure_ascii=False)
        return Response(
            content=content,
            media_type="application/json",
            headers={
                "Content-Disposition": f"attachment; filename=openapi_{safe_name}.json"
            },
        )
    else:
        content = yaml.dump(doc, allow_unicode=True, sort_keys=False)
        return Response(
            content=content,
            media_type="text/yaml",
            headers={
                "Content-Disposition": f"attachment; filename=openapi_{safe_name}.yaml"
            },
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
