"""Test pack routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.testpack import TestPackApplyRequest, TestPackImportRequest, TestPackRead
from app.services import project_service, testpack_service

router = APIRouter(prefix="/api", tags=["testpacks"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.get("/testpacks")
def list_available() -> list[dict]:
    """List available test packs on disk."""
    return testpack_service.get_available_packs()


@router.post("/testpacks/import", response_model=TestPackRead)
def import_pack(payload: TestPackImportRequest, db: DbSession) -> TestPackRead:
    """Import a test pack from disk into the database."""
    try:
        tp = testpack_service.import_pack(db, payload.pack_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return TestPackRead.model_validate(tp)


@router.get("/testpacks/imported", response_model=list[TestPackRead])
def list_imported(db: DbSession) -> list[TestPackRead]:
    """List imported test packs."""
    packs = testpack_service.list_imported_packs(db)
    return [TestPackRead.model_validate(p) for p in packs]


@router.delete("/testpacks/{pack_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_imported(pack_id: int, db: DbSession) -> Response:
    """Delete an import record without touching source files or applied assets."""
    pack = testpack_service.get_pack(db, pack_id)
    if pack is None:
        raise HTTPException(status_code=404, detail="测试包不存在")
    testpack_service.delete_imported_pack(db, pack)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/projects/{project_id}/testpacks/apply")
def apply_pack(project_id: int, payload: TestPackApplyRequest, db: DbSession) -> dict:
    """Apply an imported test pack to a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        return testpack_service.apply_pack(db, project_id, payload.pack_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
