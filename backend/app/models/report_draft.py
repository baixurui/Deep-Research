from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.db.types import SQLiteFriendlyJSONB
from app.models.enums import ReportDraftStatus


def empty_list() -> list:
    return []


def empty_object() -> dict:
    return {}


class ReportDraft(Base):
    __tablename__ = "report_drafts"
    __table_args__ = (UniqueConstraint("task_id", "version", name="uq_report_drafts_task_version"),)

    draft_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[ReportDraftStatus] = mapped_column(value_enum(ReportDraftStatus, "report_draft_status"), nullable=False)
    markdown: Mapped[str] = mapped_column(Text, nullable=False)
    sections: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    evidence_ids: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    chart_suggestions: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    coverage: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    draft_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="report_drafts")
    task: Mapped["ResearchTask"] = relationship(back_populates="report_drafts")
    citation_traces: Mapped[list["CitationTrace"]] = relationship(back_populates="draft", cascade="all, delete-orphan")
    review_records: Mapped[list["ReviewRecord"]] = relationship(back_populates="draft", cascade="all, delete-orphan")
    source_human_reviews: Mapped[list["HumanReview"]] = relationship(
        back_populates="source_draft",
        cascade="all, delete-orphan",
        foreign_keys="HumanReview.source_draft_id",
    )
    result_human_reviews: Mapped[list["HumanReview"]] = relationship(
        back_populates="result_draft",
        foreign_keys="HumanReview.result_draft_id",
    )
    export_records: Mapped[list["ExportRecord"]] = relationship(back_populates="draft", cascade="all, delete-orphan")
    knowledge_graphs: Mapped[list["KnowledgeGraph"]] = relationship(back_populates="draft", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        kwargs.setdefault("version", 1)
        kwargs.setdefault("status", ReportDraftStatus.DRAFT)
        kwargs.setdefault("sections", empty_list())
        kwargs.setdefault("evidence_ids", empty_list())
        kwargs.setdefault("chart_suggestions", empty_list())
        kwargs.setdefault("coverage", empty_object())
        kwargs.setdefault("draft_metadata", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.citation_trace import CitationTrace
from app.models.review_record import ReviewRecord
from app.models.human_review import HumanReview
from app.models.export_record import ExportRecord
from app.models.knowledge_graph import KnowledgeGraph
