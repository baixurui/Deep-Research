from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.db.types import SQLiteFriendlyJSONB
from app.models.enums import QualityReviewStatus


def empty_list() -> list:
    return []


def empty_object() -> dict:
    return {}


class ReviewRecord(Base):
    __tablename__ = "review_records"

    review_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    draft_id: Mapped[UUID] = mapped_column(ForeignKey("report_drafts.draft_id", ondelete="CASCADE"), nullable=False)
    status: Mapped[QualityReviewStatus] = mapped_column(value_enum(QualityReviewStatus, "quality_review_status"), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    decision_reason: Mapped[str] = mapped_column(Text, nullable=False)
    citation_coverage_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    direct_support_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    weak_support_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    claim_count: Mapped[int] = mapped_column(Integer, nullable=False)
    citation_count: Mapped[int] = mapped_column(Integer, nullable=False)
    blocker_count: Mapped[int] = mapped_column(Integer, nullable=False)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False)
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    thresholds: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    checks: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    findings: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    section_reviews: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    required_actions: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    review_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="review_records")
    task: Mapped["ResearchTask"] = relationship(back_populates="review_records")
    draft: Mapped["ReportDraft"] = relationship(back_populates="review_records")
    human_reviews: Mapped[list["HumanReview"]] = relationship(back_populates="quality_review")
    export_records: Mapped[list["ExportRecord"]] = relationship(back_populates="quality_review")

    def __init__(self, **kwargs):
        kwargs.setdefault("status", QualityReviewStatus.NEEDS_REVISION)
        kwargs.setdefault("score", 0)
        kwargs.setdefault("thresholds", empty_object())
        kwargs.setdefault("checks", empty_list())
        kwargs.setdefault("findings", empty_list())
        kwargs.setdefault("section_reviews", empty_list())
        kwargs.setdefault("required_actions", empty_list())
        kwargs.setdefault("review_metadata", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.human_review import HumanReview
from app.models.export_record import ExportRecord
