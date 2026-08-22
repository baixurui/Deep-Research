from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.db.types import SQLiteFriendlyJSONB
from app.models.enums import CitationSupportStatus


def empty_object() -> dict:
    return {}


class CitationTrace(Base):
    __tablename__ = "citation_traces"
    __table_args__ = (UniqueConstraint("draft_id", "citation_key", name="uq_citation_traces_draft_key"),)

    citation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    draft_id: Mapped[UUID] = mapped_column(ForeignKey("report_drafts.draft_id", ondelete="CASCADE"), nullable=False)
    evidence_id: Mapped[UUID | None] = mapped_column(ForeignKey("evidence.evidence_id", ondelete="SET NULL"))
    source_id: Mapped[UUID | None] = mapped_column(ForeignKey("sources.source_id", ondelete="SET NULL"))
    citation_key: Mapped[str] = mapped_column(String(512), nullable=False)
    citation_label: Mapped[str] = mapped_column(String(64), nullable=False)
    section_id: Mapped[str] = mapped_column(String(255), nullable=False)
    section_title: Mapped[str] = mapped_column(String(255), nullable=False)
    claim_id: Mapped[str] = mapped_column(String(255), nullable=False)
    claim_type: Mapped[str] = mapped_column(String(64), nullable=False)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    claim_status: Mapped[str] = mapped_column(String(64), nullable=False)
    support_status: Mapped[CitationSupportStatus] = mapped_column(value_enum(CitationSupportStatus, "citation_support_status"), nullable=False)
    support_score: Mapped[int] = mapped_column(Integer, nullable=False)
    support_reason: Mapped[str] = mapped_column(Text, nullable=False)
    quote_excerpt: Mapped[str | None] = mapped_column(Text)
    source_location: Mapped[str | None] = mapped_column(String(255))
    source_name: Mapped[str | None] = mapped_column(String(255))
    source_url: Mapped[str | None] = mapped_column(Text)
    source_snapshot: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    evidence_snapshot: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    trace_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="citation_traces")
    task: Mapped["ResearchTask"] = relationship(back_populates="citation_traces")
    draft: Mapped["ReportDraft"] = relationship(back_populates="citation_traces")
    evidence: Mapped["Evidence | None"] = relationship()
    source: Mapped["Source | None"] = relationship()

    def __init__(self, **kwargs):
        kwargs.setdefault("support_status", CitationSupportStatus.MISSING_EVIDENCE)
        kwargs.setdefault("support_score", 0)
        kwargs.setdefault("source_snapshot", empty_object())
        kwargs.setdefault("evidence_snapshot", empty_object())
        kwargs.setdefault("trace_metadata", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.evidence import Evidence
from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.source import Source
