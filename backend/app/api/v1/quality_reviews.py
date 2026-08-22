from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.schemas.quality_review import QualityReviewRead, QualityReviewRunRequest, QualityReviewRunResult
from app.services.quality_review_service import QualityReviewError, QualityReviewRunSummary, QualityReviewService, QualityReviewThresholds

router = APIRouter()


@router.get("/research-tasks/{task_id}/drafts/{draft_id}/quality-reviews", response_model=list[QualityReviewRead])
def list_quality_reviews(task_id: UUID, draft_id: UUID, db: Session = Depends(get_db)) -> list[QualityReviewRead]:
    reviews = run_quality_reviews(lambda: QualityReviewService(db).list_reviews(task_id, draft_id))
    return [QualityReviewRead.model_validate(review) for review in reviews]


@router.get("/research-tasks/{task_id}/quality-reviews/latest", response_model=QualityReviewRunResult)
def get_latest_quality_review(task_id: UUID, db: Session = Depends(get_db)) -> QualityReviewRunResult:
    result = run_quality_reviews(lambda: QualityReviewService(db).get_latest_review(task_id))
    return serialize_review_result(result)


@router.post(
    "/research-tasks/{task_id}/drafts/{draft_id}/quality-reviews/run",
    response_model=QualityReviewRunResult,
    status_code=status.HTTP_201_CREATED,
)
def run_quality_review(task_id: UUID, draft_id: UUID, payload: QualityReviewRunRequest, db: Session = Depends(get_db)) -> QualityReviewRunResult:
    result = run_quality_reviews(
        lambda: QualityReviewService(db).run_review(
            task_id,
            draft_id,
            thresholds=QualityReviewThresholds(
                min_citation_coverage_percent=payload.min_citation_coverage_percent,
                min_direct_support_percent=payload.min_direct_support_percent,
                max_weak_support_percent=payload.max_weak_support_percent,
                min_quality_score=payload.min_quality_score,
                allow_missing_evidence=payload.allow_missing_evidence,
                allow_source_unavailable=payload.allow_source_unavailable,
            ),
            force=payload.force,
            auto_trace=payload.auto_trace,
            created_by=payload.created_by,
        )
    )
    return serialize_review_result(result)


def run_quality_reviews(action):
    try:
        return action()
    except QualityReviewError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def serialize_review_result(result: QualityReviewRunSummary) -> QualityReviewRunResult:
    return QualityReviewRunResult(
        task_id=result.task_id,
        draft_id=result.draft_id,
        created=result.created,
        review=QualityReviewRead.model_validate(result.review),
    )
