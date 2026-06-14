"""Code scan routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.code_scan import CodeScanCreate, CodeScanRead
from app.services import code_scan_service, project_service

router = APIRouter(prefix="/api", tags=["code-scans"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post(
    "/projects/{project_id}/code-scans",
    response_model=CodeScanRead,
    status_code=status.HTTP_201_CREATED,
)
def create_scan(
    project_id: int,
    payload: CodeScanCreate,
    db: DbSession,
) -> CodeScanRead:
    """Trigger a code quality scan for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        scan = code_scan_service.create_scan(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CodeScanRead.model_validate(scan)


@router.get("/projects/{project_id}/code-scans", response_model=list[CodeScanRead])
def list_scans(project_id: int, db: DbSession) -> list[CodeScanRead]:
    """List code scans for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    scans = code_scan_service.list_scans(db, project_id)
    return [CodeScanRead.model_validate(s) for s in scans]


@router.get("/code-scans/{scan_id}", response_model=CodeScanRead)
def get_scan(scan_id: int, db: DbSession) -> CodeScanRead:
    """Get a code scan by id."""
    scan = code_scan_service.get_scan(db, scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail="Scan not found")
    return CodeScanRead.model_validate(scan)
