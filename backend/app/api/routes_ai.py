"""AI routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.schemas.ai import (
    AiRecordRead,
    AiRecordReviewRequest,
    GenerateTestCasesRequest,
    GenerateTestCasesResponse,
    SummarizeFailureRequest,
    SummarizeFailureResponse,
)
from app.services import ai_service, endpoint_service, project_service

router = APIRouter(prefix="/api", tags=["ai"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.post(
    "/ai/generate-test-cases",
    response_model=GenerateTestCasesResponse,
)
def generate_test_cases(
    payload: GenerateTestCasesRequest, db: DbSession
) -> GenerateTestCasesResponse:
    """Generate AI test case drafts for an endpoint."""
    if project_service.get_project(db, payload.project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    endpoint = endpoint_service.get_endpoint(db, payload.endpoint_id)
    if endpoint is None or endpoint.project_id != payload.project_id:
        raise HTTPException(status_code=404, detail="Endpoint not found for project")

    result = ai_service.generate_cases_for_endpoint(db, payload.project_id, endpoint, payload.count)
    return GenerateTestCasesResponse(**result)


@router.post(
    "/ai/summarize-failure",
    response_model=SummarizeFailureResponse,
)
def summarize_failure(payload: SummarizeFailureRequest, db: DbSession) -> SummarizeFailureResponse:
    """Summarize a test failure using AI."""

    # Find the test result
    from app.models.test_result import TestResult as TestResultModel

    tr = db.get(TestResultModel, payload.test_result_id)
    if tr is None:
        raise HTTPException(status_code=404, detail="Test result not found")

    result = ai_service.summarize_test_failure(db, tr)
    return SummarizeFailureResponse(**result)


@router.get("/projects/{project_id}/ai-records", response_model=list[AiRecordRead])
def list_ai_records(project_id: int, db: DbSession) -> list[AiRecordRead]:
    """List AI records for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    records = ai_service.list_ai_records(db, project_id)
    return [AiRecordRead.model_validate(r) for r in records]


@router.post("/ai-records/{record_id}/review", response_model=AiRecordRead)
def review_ai_record(record_id: int, payload: AiRecordReviewRequest, db: DbSession) -> AiRecordRead:
    """Accept or reject an AI record."""
    record = ai_service.get_ai_record(db, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="AI record not found")
    updated = ai_service.review_ai_record(db, record, payload.action)
    return AiRecordRead.model_validate(updated)
