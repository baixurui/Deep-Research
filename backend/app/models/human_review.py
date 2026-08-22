from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.db.types import SQLiteFriendlyJSONB
from app.models.enums import HumanReviewRevisionMode, HumanReviewStatus


def empty_list() -> list:
    return []


def empty_object() -> dict:
    return {}


class HumanReview(Base):
    __tablename__ = "human_review_records"

    revision_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    source_draft_id: Mapped[UUID] = mapped_column(ForeignKey("report_drafts.draft_id", ondelete="CASCADE"), nullable=False)
    result_draft_id: Mapped[UUID | None] = mapped_column(ForeignKey("report_drafts.draft_id", ondelete="SET NULL"))
    quality_review_id: Mapped[UUID | None] = mapped_column(ForeignKey("review_records.review_id", ondelete="SET NULL"))
    status: Mapped[HumanReviewStatus] = mapped_column(value_enum(HumanReviewStatus, "human_review_status"), nullable=False)
    revision_mode: Mapped[HumanReviewRevisionMode] = mapped_column(value_enum(HumanReviewRevisionMode, "human_review_revision_mode"), nullable=False)
    reviewer_id: Mapped[str] = mapped_column(String(255), nullable=False)
    section_id: Mapped[str] = mapped_column(String(255), nullable=False)
    instruction: Mapped[str] = mapped_column(Text, nullable=False)
    original_section_snapshot: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    revised_section_snapshot: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    required_actions_snapshot: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    markdown_patch: Mapped[str | None] = mapped_column(Text)
    change_summary: Mapped[str] = mapped_column(Text, nullable=False)
    review_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="human_reviews")
    task: Mapped["ResearchTask"] = relationship(back_populates="human_reviews")
    source_draft: Mapped["ReportDraft"] = relationship(
        back_populates="source_human_reviews",
        foreign_keys=[source_draft_id],
    )
    result_draft: Mapped["ReportDraft | None"] = relationship(
        back_populates="result_human_reviews",
        foreign_keys=[result_draft_id],
    )
    quality_review: Mapped["ReviewRecord | None"] = relationship(back_populates="human_reviews")
    export_records: Mapped[list["ExportRecord"]] = relationship(back_populates="human_review")

    def __init__(self, **kwargs):
        kwargs.setdefault("status", HumanReviewStatus.APPLIED)
        kwargs.setdefault("revision_mode", HumanReviewRevisionMode.SECTION_RERUN)
        kwargs.setdefault("original_section_snapshot", empty_object())
        kwargs.setdefault("revised_section_snapshot", empty_object())
        kwargs.setdefault("required_actions_snapshot", empty_list())
        kwargs.setdefault("review_metadata", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.review_record import ReviewRecord
from app.models.shared_workspace import SharedWorkspace
from app.models.export_record import ExportRecord
