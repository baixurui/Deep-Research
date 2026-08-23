from __future__ import annotations

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.models.export_record import ExportRecord
from app.schemas.report_export import ReportExportCreateRequest, ReportExportCreateResult, ReportExportRead
from app.services.report_export_service import ExportOptions, ReportExportError, ReportExportService, ReportExportSummary

router = APIRouter()


@router.get("/research-tasks/{task_id}/drafts/{draft_id}/exports", response_model=list[ReportExportRead])
def list_report_exports(task_id: UUID, draft_id: UUID, db: Session = Depends(get_db)) -> list[ReportExportRead]:
    exports = run_report_exports(lambda: ReportExportService(db).list_exports(task_id, draft_id))
    return [serialize_export(export) for export in exports]


@router.get("/research-tasks/{task_id}/exports/latest", response_model=ReportExportCreateResult)
def get_latest_report_export(task_id: UUID, db: Session = Depends(get_db)) -> ReportExportCreateResult:
    result = run_report_exports(lambda: ReportExportService(db).get_latest_export(task_id))
    return serialize_export_result(result)


@router.post(
    "/research-tasks/{task_id}/drafts/{draft_id}/exports",
    response_model=ReportExportCreateResult,
    status_code=status.HTTP_201_CREATED,
)
def create_report_export(
    task_id: UUID,
    draft_id: UUID,
    payload: ReportExportCreateRequest,
    db: Session = Depends(get_db),
) -> ReportExportCreateResult:
    result = run_report_exports(
        lambda: ReportExportService(db).create_export(
            task_id,
            draft_id,
            options=ExportOptions(
                export_format=payload.export_format,
                require_quality_passed=payload.require_quality_passed,
                include_citations=payload.include_citations,
                include_quality_review=payload.include_quality_review,
                include_human_review=payload.include_human_review,
                include_evidence=payload.include_evidence,
                include_sources=payload.include_sources,
                include_evidence_map=payload.include_evidence_map,
                include_knowledge_graph=payload.include_knowledge_graph,
            ),
            created_by=payload.created_by,
        )
    )
    return serialize_export_result(result)


@router.get("/research-tasks/{task_id}/exports/{export_id}/download")
def download_report_export(task_id: UUID, export_id: UUID, db: Session = Depends(get_db)) -> FileResponse:
    export = run_report_exports(lambda: ReportExportService(db).get_export(task_id, export_id))
    if not export.package_path:
        raise HTTPException(status_code=404, detail="导出包文件不存在。")
    path = Path(export.package_path)
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="导出包文件不存在。")
    return FileResponse(path, media_type="application/zip", filename=path.name)


def run_report_exports(action):
    try:
        return action()
    except ReportExportError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def serialize_export_result(result: ReportExportSummary) -> ReportExportCreateResult:
    return ReportExportCreateResult(
        task_id=result.task_id,
        draft_id=result.draft_id,
        created=result.created,
        export=serialize_export(result.export),
    )


def serialize_export(export: ExportRecord) -> ReportExportRead:
    return ReportExportRead.model_validate(export).model_copy(
        update={"download_url": f"/api/v1/research-tasks/{export.task_id}/exports/{export.export_id}/download"}
    )
