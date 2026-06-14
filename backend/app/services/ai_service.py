"""AI service — orchestrates AI operations and persists AiRecords."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.case_generator import CaseGenerationError, generate_test_cases
from app.ai.failure_summarizer import SummarizeError, summarize_failure
from app.models.ai_record import AiRecord
from app.models.endpoint import Endpoint
from app.models.test_case import TestCase, TestStep
from app.models.test_result import TestResult


def generate_cases_for_endpoint(
    db: Session,
    project_id: int,
    endpoint: Endpoint,
    count: int = 3,
) -> dict[str, Any]:
    """Generate test case drafts for an endpoint and save as pending_review."""
    endpoint_data = {
        "method": endpoint.method,
        "path": endpoint.path,
        "summary": endpoint.summary,
        "description": endpoint.description,
        "request_schema": endpoint.request_schema,
        "response_schema": endpoint.response_schema,
    }

    context: dict[str, Any] = {
        "project_id": project_id,
        "endpoint_id": endpoint.id,
    }

    # Call AI
    error_msg: str | None = None
    generated: list[dict[str, Any]] = []
    try:
        generated = generate_test_cases(endpoint_data, context, count)
    except CaseGenerationError as exc:
        error_msg = str(exc)

    # Save AiRecord
    input_context = {"endpoint": endpoint_data, "context": context, "count": count}
    output_content = json.dumps(generated) if generated else None

    ai_record = AiRecord(
        project_id=project_id,
        related_type="endpoint",
        related_id=endpoint.id,
        task_type="generate_test_cases",
        input_context=input_context,
        output_content=output_content,
        parsed_output={"cases": generated} if generated else None,
        review_status="pending_review" if generated else "not_required",
        error_message=error_msg,
        created_at=datetime.now(UTC),
    )
    db.add(ai_record)
    db.commit()
    db.refresh(ai_record)

    # Create test cases as pending_review
    case_count = 0
    for case_dict in generated:
        try:
            case_count += _create_case_from_ai(db, project_id, endpoint.id, case_dict)
        except Exception:
            continue

    return {"ai_record_id": ai_record.id, "case_count": case_count}


def summarize_test_failure(
    db: Session,
    test_result: TestResult,
) -> dict[str, Any]:
    """Generate a failure summary for a test result."""
    result_data = {
        "response_status_code": test_result.response_status_code,
        "response_headers": test_result.response_headers,
        "response_body_truncated": test_result.response_body_truncated,
        "response_time_ms": test_result.response_time_ms,
        "assertion_results": test_result.assertion_results,
        "error_message": test_result.error_message,
    }

    error_msg: str | None = None
    summary: dict[str, Any] = {}
    try:
        summary = summarize_failure(result_data)
    except SummarizeError as exc:
        error_msg = str(exc)

    # Find project_id from test run
    run = test_result.test_run
    project_id = run.project_id if run else 0

    ai_record = AiRecord(
        project_id=project_id,
        related_type="test_result",
        related_id=test_result.id,
        task_type="summarize_failure",
        input_context={"test_result": result_data},
        output_content=json.dumps(summary) if summary else None,
        parsed_output=summary or None,
        review_status="not_required",
        error_message=error_msg,
        created_at=datetime.now(UTC),
    )
    db.add(ai_record)
    db.commit()
    db.refresh(ai_record)

    return {
        "ai_record_id": ai_record.id,
        **summary,
    }


def list_ai_records(db: Session, project_id: int) -> list[AiRecord]:
    """List AI records for a project."""
    return list(
        db.scalars(
            select(AiRecord).where(AiRecord.project_id == project_id).order_by(AiRecord.id.desc())
        ).all()
    )


def get_ai_record(db: Session, record_id: int) -> AiRecord | None:
    """Get an AI record by id."""
    return db.get(AiRecord, record_id)


def review_ai_record(db: Session, record: AiRecord, action: str) -> AiRecord:
    """Accept or reject an AI record."""
    if action == "accept":
        record.review_status = "accepted"
        # If this record generated test cases, approve them
        if record.parsed_output and record.related_type == "endpoint":
            _approve_generated_cases(db, record)
    elif action == "reject":
        record.review_status = "rejected"
    db.commit()
    db.refresh(record)
    return record


# ── helpers ───────────────────────────────────────────────────────────────


def _create_case_from_ai(
    db: Session,
    project_id: int,
    endpoint_id: int,
    case_dict: dict[str, Any],
) -> int:
    """Create a TestCase + TestSteps from an AI-generated case dict."""
    tc = TestCase(
        project_id=project_id,
        endpoint_id=endpoint_id,
        name=case_dict.get("name", "AI Generated Case"),
        description=case_dict.get("description"),
        case_type=case_dict.get("case_type", "api"),
        priority=case_dict.get("priority", "P2"),
        source="ai_generated",
        status="pending_review",
        tags=list(case_dict.get("tags") or []) + ["ai_generated"],
        preconditions={},
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    db.add(tc)
    db.flush()

    for i, step_dict in enumerate(case_dict.get("steps") or []):
        step = TestStep(
            test_case_id=tc.id,
            step_order=i + 1,
            name=step_dict.get("name", f"step-{i + 1}"),
            method=step_dict.get("method", "GET"),
            path=step_dict.get("path", "/"),
            headers=dict(step_dict.get("headers") or {}),
            query_params=dict(step_dict.get("query_params") or {}),
            request_body=dict(step_dict.get("request_body") or {}),
            form_data=dict(step_dict.get("form_data") or {}),
            file_refs=dict(step_dict.get("file_refs") or {}),
            assertions=list(step_dict.get("assertions") or []),
            extractors=list(step_dict.get("extractors") or []),
            continue_on_failure=step_dict.get("continue_on_failure", False),
            timeout_seconds=step_dict.get("timeout_seconds"),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        db.add(step)

    db.commit()
    return 1


def _approve_generated_cases(db: Session, record: AiRecord) -> None:
    """Approve all test cases generated by this AI record."""
    # Find test cases created around the same time for this endpoint
    if record.related_id is None:
        return
    cases = list(
        db.scalars(
            select(TestCase).where(
                TestCase.endpoint_id == record.related_id,
                TestCase.source == "ai_generated",
                TestCase.status == "pending_review",
            )
        ).all()
    )
    for case in cases:
        case.status = "approved"
    db.commit()
