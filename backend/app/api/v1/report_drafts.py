from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.schemas.report_draft import (
    DraftChartUpdateRequest,
    DraftChartUpdateResult,
    ReportDraftGenerateRequest,
    ReportDraftGenerationResult,
    ReportDraftRead,
)
from app.services.report_draft_service import DraftChartUpdateSummary, ReportDraftError, ReportDraftGenerationSummary, ReportDraftService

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


@router.get("/research-tasks/{task_id}/drafts/{draft_id}/charts/{chart_id}/svg")
def get_report_draft_chart_svg(task_id: UUID, draft_id: UUID, chart_id: str, db: Session = Depends(get_db)) -> FileResponse:
    path = run_drafts(lambda: ReportDraftService(db).get_chart_asset_path(task_id, draft_id, chart_id, asset_kind="svg"))
    return FileResponse(path, media_type="image/svg+xml", filename=path.name)


@router.get("/research-tasks/{task_id}/drafts/{draft_id}/charts/{chart_id}/data")
def get_report_draft_chart_data(task_id: UUID, draft_id: UUID, chart_id: str, db: Session = Depends(get_db)) -> FileResponse:
    path = run_drafts(lambda: ReportDraftService(db).get_chart_asset_path(task_id, draft_id, chart_id, asset_kind="data"))
    return FileResponse(path, media_type="application/json", filename=path.name)


@router.patch("/research-tasks/{task_id}/drafts/{draft_id}/charts/{chart_id}", response_model=DraftChartUpdateResult)
def update_report_draft_chart(
    task_id: UUID,
    draft_id: UUID,
    chart_id: str,
    payload: DraftChartUpdateRequest,
    db: Session = Depends(get_db),
) -> DraftChartUpdateResult:
    update_payload = payload.model_dump(exclude_unset=True)
    update_payload["edited_by"] = payload.edited_by
    result = run_drafts(lambda: ReportDraftService(db).update_chart(task_id, draft_id, chart_id, update=update_payload))
    return serialize_chart_update_result(result)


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


def serialize_chart_update_result(result: DraftChartUpdateSummary) -> DraftChartUpdateResult:
    return DraftChartUpdateResult(
        task_id=result.task_id,
        draft_id=result.draft_id,
        chart_id=result.chart_id,
        updated=result.updated,
        chart=result.chart,
        draft=ReportDraftRead.model_validate(result.draft),
    )
