from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.models.enums import EvidenceStatus
from app.schemas.evidence import EvidenceExtractRequest, EvidenceExtractionResult, EvidenceRead
from app.services.evidence_service import EvidenceExtractionError, EvidenceExtractionSummary, EvidenceService

router = APIRouter()


@router.get("/research-tasks/{task_id}/evidence", response_model=list[EvidenceRead])
def list_evidence(
    task_id: UUID,
    source_id: UUID | None = Query(default=None),
    status_filter: EvidenceStatus | None = Query(default=None, alias="status"),
    subject: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[EvidenceRead]:
    evidence = run_evidence(lambda: EvidenceService(db).list_evidence(task_id, source_id=source_id, status=status_filter, subject=subject))
    return [EvidenceRead.model_validate(item) for item in evidence]


@router.get("/research-tasks/{task_id}/sources/{source_id}/evidence", response_model=list[EvidenceRead])
def list_source_evidence(task_id: UUID, source_id: UUID, db: Session = Depends(get_db)) -> list[EvidenceRead]:
    evidence = run_evidence(lambda: EvidenceService(db).list_source_evidence(task_id, source_id))
    return [EvidenceRead.model_validate(item) for item in evidence]


@router.post(
    "/research-tasks/{task_id}/evidence/extract",
    response_model=EvidenceExtractionResult,
    status_code=status.HTTP_201_CREATED,
)
def extract_evidence(task_id: UUID, payload: EvidenceExtractRequest, db: Session = Depends(get_db)) -> EvidenceExtractionResult:
    result = run_evidence(
        lambda: EvidenceService(db).extract_evidence(
            task_id,
            source_ids=payload.source_ids,
            force=payload.force,
            created_by=payload.created_by,
        )
    )
    return serialize_extraction_result(result)


def run_evidence(action):
    try:
        return action()
    except EvidenceExtractionError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def serialize_extraction_result(result: EvidenceExtractionSummary) -> EvidenceExtractionResult:
    return EvidenceExtractionResult(
        task_id=result.task_id,
        evidence_count=result.evidence_count,
        created_count=result.created_count,
        skipped_count=result.skipped_count,
        sources_scanned=result.sources_scanned,
        sources_without_text=result.sources_without_text,
        evidence=[EvidenceRead.model_validate(item) for item in result.evidence],
    )
