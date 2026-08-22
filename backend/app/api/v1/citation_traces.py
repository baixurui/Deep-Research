from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.schemas.citation_trace import CitationTraceGenerateRequest, CitationTraceGenerationResult, CitationTraceRead
from app.services.citation_trace_service import CitationTraceError, CitationTraceGenerationSummary, CitationTraceService

router = APIRouter()


@router.get("/research-tasks/{task_id}/drafts/{draft_id}/citations", response_model=list[CitationTraceRead])
def list_citation_traces(task_id: UUID, draft_id: UUID, db: Session = Depends(get_db)) -> list[CitationTraceRead]:
    traces = run_citation_traces(lambda: CitationTraceService(db).list_traces(task_id, draft_id))
    return [CitationTraceRead.model_validate(trace) for trace in traces]


@router.get("/research-tasks/{task_id}/citations/latest", response_model=CitationTraceGenerationResult)
def get_latest_citation_traces(task_id: UUID, db: Session = Depends(get_db)) -> CitationTraceGenerationResult:
    result = run_citation_traces(lambda: CitationTraceService(db).get_latest_traces(task_id))
    return serialize_generation_result(result)


@router.post(
    "/research-tasks/{task_id}/drafts/{draft_id}/citations/trace",
    response_model=CitationTraceGenerationResult,
    status_code=status.HTTP_201_CREATED,
)
def trace_report_draft_citations(
    task_id: UUID,
    draft_id: UUID,
    payload: CitationTraceGenerateRequest,
    db: Session = Depends(get_db),
) -> CitationTraceGenerationResult:
    result = run_citation_traces(lambda: CitationTraceService(db).trace_draft(task_id, draft_id, force=payload.force, created_by=payload.created_by))
    return serialize_generation_result(result)


def run_citation_traces(action):
    try:
        return action()
    except CitationTraceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def serialize_generation_result(result: CitationTraceGenerationSummary) -> CitationTraceGenerationResult:
    return CitationTraceGenerationResult(
        task_id=result.task_id,
        draft_id=result.draft_id,
        created=result.created,
        citation_count=result.citation_count,
        claim_count=result.claim_count,
        cited_claim_count=result.cited_claim_count,
        direct_support_count=result.direct_support_count,
        weak_support_count=result.weak_support_count,
        missing_evidence_count=result.missing_evidence_count,
        source_unavailable_count=result.source_unavailable_count,
        citation_coverage_percent=result.citation_coverage_percent,
        direct_support_percent=result.direct_support_percent,
        traces=[CitationTraceRead.model_validate(trace) for trace in result.traces],
    )
