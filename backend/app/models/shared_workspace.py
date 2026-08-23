from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID

from app.db.types import SQLiteFriendlyJSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.models.enums import WorkspaceInitStatus, WorkspacePoolStatus


def default_pool_statuses() -> dict[str, str]:
    return {
        "source": WorkspacePoolStatus.EMPTY.value,
        "evidence": WorkspacePoolStatus.EMPTY.value,
        "draft": WorkspacePoolStatus.EMPTY.value,
        "chart": WorkspacePoolStatus.EMPTY.value,
        "review": WorkspacePoolStatus.EMPTY.value,
    }


class SharedWorkspace(Base):
    __tablename__ = "shared_workspaces"

    workspace_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), unique=True, nullable=False)
    pool_statuses: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    source_pool_status: Mapped[WorkspacePoolStatus] = mapped_column(value_enum(WorkspacePoolStatus, "workspace_pool_status"), nullable=False)
    evidence_pool_status: Mapped[WorkspacePoolStatus] = mapped_column(value_enum(WorkspacePoolStatus, "workspace_pool_status", create_type=False), nullable=False)
    draft_pool_status: Mapped[WorkspacePoolStatus] = mapped_column(value_enum(WorkspacePoolStatus, "workspace_pool_status", create_type=False), nullable=False)
    chart_pool_status: Mapped[WorkspacePoolStatus] = mapped_column(value_enum(WorkspacePoolStatus, "workspace_pool_status", create_type=False), nullable=False)
    review_record_status: Mapped[WorkspacePoolStatus] = mapped_column(value_enum(WorkspacePoolStatus, "workspace_pool_status", create_type=False), nullable=False)
    init_status: Mapped[WorkspaceInitStatus] = mapped_column(value_enum(WorkspaceInitStatus, "workspace_init_status"), nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(String(2000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    task: Mapped["ResearchTask"] = relationship(back_populates="workspace")
    sources: Mapped[list["Source"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    source_discovery_runs: Mapped[list["SourceDiscoveryRun"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    source_discovery_candidates: Mapped[list["SourceDiscoveryCandidate"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    evidence_items: Mapped[list["Evidence"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    report_drafts: Mapped[list["ReportDraft"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    citation_traces: Mapped[list["CitationTrace"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    review_records: Mapped[list["ReviewRecord"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    human_reviews: Mapped[list["HumanReview"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    export_records: Mapped[list["ExportRecord"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    artifacts: Mapped[list["WorkspaceArtifact"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    knowledge_graphs: Mapped[list["KnowledgeGraph"]] = relationship(back_populates="workspace", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        kwargs.setdefault("pool_statuses", default_pool_statuses())
        kwargs.setdefault("source_pool_status", WorkspacePoolStatus.EMPTY)
        kwargs.setdefault("evidence_pool_status", WorkspacePoolStatus.EMPTY)
        kwargs.setdefault("draft_pool_status", WorkspacePoolStatus.EMPTY)
        kwargs.setdefault("chart_pool_status", WorkspacePoolStatus.EMPTY)
        kwargs.setdefault("review_record_status", WorkspacePoolStatus.EMPTY)
        kwargs.setdefault("init_status", WorkspaceInitStatus.PENDING)
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.research_task import ResearchTask
from app.models.source import Source
from app.models.source_discovery import SourceDiscoveryCandidate, SourceDiscoveryRun
from app.models.evidence import Evidence
from app.models.report_draft import ReportDraft
from app.models.citation_trace import CitationTrace
from app.models.review_record import ReviewRecord
from app.models.human_review import HumanReview
from app.models.export_record import ExportRecord
from app.models.workspace_artifact import WorkspaceArtifact
from app.models.knowledge_graph import KnowledgeGraph
