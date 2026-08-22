from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.schemas.human_review import HumanReviewApplyRequest, HumanReviewApplyResult, HumanReviewRead
from app.schemas.report_draft import ReportDraftRead
from app.services.human_review_service import HumanReviewError, HumanReviewRevisionSummary, HumanReviewService

router = APIRouter()


@router.get("/research-tasks/{task_id}/drafts/{draft_id}/human-reviews", response_model=list[HumanReviewRead])
def list_human_reviews(task_id: UUID, draft_id: UUID, db: Session = Depends(get_db)) -> list[HumanReviewRead]:
    revisions = run_human_reviews(lambda: HumanReviewService(db).list_reviews(task_id, draft_id))
    return [HumanReviewRead.model_validate(revision) for revision in revisions]


@router.get("/research-tasks/{task_id}/human-reviews/latest", response_model=HumanReviewApplyResult)
def get_latest_human_review(task_id: UUID, db: Session = Depends(get_db)) -> HumanReviewApplyResult:
    result = run_human_reviews(lambda: HumanReviewService(db).get_latest_review(task_id))
    return serialize_revision_result(result)


@router.post(
    "/research-tasks/{task_id}/drafts/{draft_id}/human-reviews/apply",
    response_model=HumanReviewApplyResult,
    status_code=status.HTTP_201_CREATED,
)
def apply_human_review(task_id: UUID, draft_id: UUID, payload: HumanReviewApplyRequest, db: Session = Depends(get_db)) -> HumanReviewApplyResult:
    result = run_human_reviews(
        lambda: HumanReviewService(db).apply_revision(
            task_id,
            draft_id,
            reviewer_id=payload.reviewer_id,
            revision_mode=payload.revision_mode,
            section_id=payload.section_id,
            instruction=payload.instruction,
            quality_review_id=payload.quality_review_id,
            replacement_summary=payload.replacement_summary,
            replacement_claims=[claim.model_dump(mode="json") for claim in payload.replacement_claims] if payload.replacement_claims is not None else None,
            clear_missing_evidence_note=payload.clear_missing_evidence_note,
            created_by=payload.created_by,
        )
    )
    return serialize_revision_result(result)


def run_human_reviews(action):
    try:
        return action()
    except HumanReviewError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def serialize_revision_result(result: HumanReviewRevisionSummary) -> HumanReviewApplyResult:
    return HumanReviewApplyResult(
        task_id=result.task_id,
        source_draft_id=result.source_draft_id,
        result_draft_id=result.result_draft_id,
        created=result.created,
        revision=HumanReviewRead.model_validate(result.revision),
        draft=ReportDraftRead.model_validate(result.draft),
    )
