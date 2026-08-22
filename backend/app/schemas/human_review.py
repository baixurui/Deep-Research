from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.enums import HumanReviewRevisionMode, HumanReviewStatus
from app.schemas.common import SchemaBase
from app.schemas.report_draft import DraftClaimRead, ReportDraftRead


class HumanReviewRead(SchemaBase):
    revision_id: UUID
    workspace_id: UUID
    task_id: UUID
    source_draft_id: UUID
    result_draft_id: UUID | None
    quality_review_id: UUID | None
    status: HumanReviewStatus
    revision_mode: HumanReviewRevisionMode
    reviewer_id: str
    section_id: str
    instruction: str
    original_section_snapshot: dict
    revised_section_snapshot: dict
    required_actions_snapshot: list[dict]
    markdown_patch: str | None
    change_summary: str
    metadata: dict = Field(validation_alias="review_metadata")
    created_by: str
    created_at: datetime
    updated_at: datetime


class HumanReviewApplyRequest(SchemaBase):
    reviewer_id: str = Field(default="local-user", min_length=1, max_length=255)
    revision_mode: HumanReviewRevisionMode = HumanReviewRevisionMode.SECTION_RERUN
    section_id: str | None = Field(default=None, max_length=255)
    instruction: str = Field(min_length=1, max_length=2000)
    quality_review_id: UUID | None = None
    replacement_summary: str | None = Field(default=None, max_length=4000)
    replacement_claims: list[DraftClaimRead] | None = None
    clear_missing_evidence_note: bool = True
    created_by: str = Field(default="local-user", min_length=1, max_length=255)


class HumanReviewApplyResult(SchemaBase):
    task_id: UUID
    source_draft_id: UUID
    result_draft_id: UUID
    created: bool
    revision: HumanReviewRead
    draft: ReportDraftRead
