from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.schemas.report_draft import ReportDraftGenerateRequest, ReportDraftGenerationResult, ReportDraftRead
from app.services.report_draft_service import ReportDraftError, ReportDraftGenerationSummary, ReportDraftService

router = APIRouter()


@router.get("/research-tasks/{task_id}/drafts", response_model=list[ReportDraftRead])
def list_report_drafts(task_id: UUID, db: Session = Depends(get_db)) -> list[ReportDraftRead]:
    drafts = run_drafts(lambda: ReportDraftService(db).list_drafts(task_id))
    return [ReportDraftRead.model_validate(draft) for draft in drafts]


@router.get("/research-tasks/{task_id}/drafts/latest", response_model=ReportDraftRead)
def get_latest_report_draft(task_id: UUID, db: Session = Depends(get_db)) -> ReportDraftRead:
    draft = run_drafts(lambda: ReportDraftService(db).get_latest_draft(task_id))
    return ReportDraftRead.model_validate(draft)


@router.get("/research-tasks/{task_id}/drafts/{draft_id}", response_model=ReportDraftRead)
def get_report_draft(task_id: UUID, draft_id: UUID, db: Session = Depends(get_db)) -> ReportDraftRead:
    draft = run_drafts(lambda: ReportDraftService(db).get_draft(task_id, draft_id))
    return ReportDraftRead.model_validate(draft)


@router.post(
    "/research-tasks/{task_id}/drafts/generate",
    response_model=ReportDraftGenerationResult,
    status_code=status.HTTP_201_CREATED,
)
def generate_report_draft(task_id: UUID, payload: ReportDraftGenerateRequest, db: Session = Depends(get_db)) -> ReportDraftGenerationResult:
    result = run_drafts(
        lambda: ReportDraftService(db).generate_draft(
            task_id,
            force=payload.force,
            created_by=payload.created_by,
            max_evidence_per_section=payload.max_evidence_per_section,
        )
    )
    return serialize_generation_result(result)


def run_drafts(action):
    try:
        return action()
    except ReportDraftError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def serialize_generation_result(result: ReportDraftGenerationSummary) -> ReportDraftGenerationResult:
    return ReportDraftGenerationResult(
        task_id=result.task_id,
        created=result.created,
        evidence_count=result.evidence_count,
        sections_ready_count=result.sections_ready_count,
        sections_needing_evidence_count=result.sections_needing_evidence_count,
        chart_count=result.chart_count,
        draft=ReportDraftRead.model_validate(result.draft),
    )
