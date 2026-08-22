from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.enums import QualityReviewStatus
from app.schemas.common import SchemaBase


class QualityReviewRead(SchemaBase):
    review_id: UUID
    workspace_id: UUID
    task_id: UUID
    draft_id: UUID
    status: QualityReviewStatus
    score: int
    decision_reason: str
    citation_coverage_percent: int
    direct_support_percent: int
    weak_support_percent: int
    claim_count: int
    citation_count: int
    blocker_count: int
    warning_count: int
    input_fingerprint: str
    thresholds: dict
    checks: list[dict]
    findings: list[dict]
    section_reviews: list[dict]
    required_actions: list[dict]
    metadata: dict = Field(validation_alias="review_metadata")
    created_by: str
    created_at: datetime
    updated_at: datetime


class QualityReviewRunRequest(SchemaBase):
    force: bool = False
    auto_trace: bool = True
    created_by: str = Field(default="local-user", min_length=1, max_length=255)
    min_citation_coverage_percent: int = Field(default=85, ge=0, le=100)
    min_direct_support_percent: int = Field(default=60, ge=0, le=100)
    max_weak_support_percent: int = Field(default=30, ge=0, le=100)
    min_quality_score: int = Field(default=75, ge=0, le=100)
    allow_missing_evidence: bool = False
    allow_source_unavailable: bool = False


class QualityReviewRunResult(SchemaBase):
    task_id: UUID
    draft_id: UUID
    created: bool
    review: QualityReviewRead
