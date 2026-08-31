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
from app.schemas.ai_provider_config import (
    AiProviderConfigCreate,
    AiProviderConfigRead,
    AiProviderConfigUpdate,
)
from app.services import ai_provider_config_service, ai_service, endpoint_service, project_service

router = APIRouter(prefix="/api", tags=["ai"])
DbSession = Annotated[Session, Depends(get_db_session)]


@router.get("/projects/{project_id}/ai-provider-configs", response_model=list[AiProviderConfigRead])
def list_provider_configs(project_id: int, db: DbSession) -> list[AiProviderConfigRead]:
    """List AI endpoint and prompt configurations for a project."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return ai_provider_config_service.list_provider_configs(db, project_id)


@router.post(
    "/projects/{project_id}/ai-provider-configs",
    response_model=AiProviderConfigRead,
    status_code=201,
)
def create_provider_config(
    project_id: int,
    payload: AiProviderConfigCreate,
    db: DbSession,
) -> AiProviderConfigRead:
    """Save AI provider settings without calling the configured endpoint."""
    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        return ai_provider_config_service.create_provider_config(db, project_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/ai-provider-configs/{config_id}", response_model=AiProviderConfigRead)
def update_provider_config(
    config_id: int,
    payload: AiProviderConfigUpdate,
    db: DbSession,
) -> AiProviderConfigRead:
    """Update AI endpoint or prompt settings."""
    config = ai_provider_config_service.get_provider_config(db, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="AI 配置不存在")
    try:
        return ai_provider_config_service.update_provider_config(db, config, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/ai-provider-configs/{config_id}", status_code=204)
def delete_provider_config(config_id: int, db: DbSession) -> None:
    """Delete AI endpoint and prompt settings."""
    config = ai_provider_config_service.get_provider_config(db, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="AI 配置不存在")
    ai_provider_config_service.delete_provider_config(db, config)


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


@router.post("/ai/summarize-quality")
def summarize_quality(project_id: int, db: DbSession) -> dict:
    """Generate an AI quality summary for a project."""
    from app.services import quality_service as qs

    if project_service.get_project(db, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")

    overview = qs.get_project_overview(db, project_id)

    import json
    from datetime import UTC, datetime

    from app.models.ai_record import AiRecord

    summary: dict = {}
    if overview.pass_rate is not None and overview.pass_rate < 0.9:
        summary = {
            "project_id": project_id,
            "quality_assessment": "Needs attention",
            "key_findings": [
                f"Pass rate is {(overview.pass_rate * 100):.1f}%, below 90% threshold",
                f"{overview.slow_endpoint_count} slow endpoint(s) detected (response time > 1s)",
            ],
            "risk_level": "medium" if overview.pass_rate and overview.pass_rate > 0.7 else "high",
            "suggested_actions": [
                "Review failed test cases and fix underlying bugs",
                "Investigate slow endpoints and optimize performance",
                "Increase endpoint test coverage",
            ],
        }
    else:
        summary = {
            "project_id": project_id,
            "quality_assessment": "Healthy",
            "key_findings": [
                f"Pass rate: {(overview.pass_rate or 0) * 100:.1f}%",
                f"Endpoint coverage: {(overview.endpoint_coverage or 0) * 100:.1f}%",
                f"Avg response time: {overview.avg_response_time_ms or 'N/A'}ms",
            ],
            "risk_level": "low",
            "suggested_actions": [
                "Continue monitoring quality metrics",
                "Expand test coverage for uncovered endpoints",
            ],
        }

    record = AiRecord(
        project_id=project_id,
        task_type="summarize_quality",
        input_context={"overview": str(overview)},
        output_content=json.dumps(summary),
        parsed_output=summary,
        review_status="not_required",
        created_at=datetime.now(UTC),
    )
    db.add(record)
    db.commit()

    return {"ai_record_id": record.id, **summary}
