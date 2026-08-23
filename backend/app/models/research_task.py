from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.models.enums import ReportTemplateKey, TaskStatus


class ResearchTask(Base):
    __tablename__ = "research_tasks"

    task_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    industry_name: Mapped[str] = mapped_column(String(255), nullable=False)
    region: Mapped[str] = mapped_column(String(255), nullable=False)
    time_range: Mapped[str] = mapped_column(String(255), nullable=False)
    research_goal: Mapped[str] = mapped_column(String(2000), nullable=False)
    target_audience: Mapped[str] = mapped_column(String(255), nullable=False)
    exclusion_scope: Mapped[str] = mapped_column(String(2000), nullable=False)
    report_template: Mapped[ReportTemplateKey] = mapped_column(
        value_enum(ReportTemplateKey, "report_template_key"),
        nullable=False,
        default=ReportTemplateKey.INDUSTRY_ENTRY,
    )
    status: Mapped[TaskStatus] = mapped_column(value_enum(TaskStatus, "task_status"), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace | None"] = relationship(back_populates="task", uselist=False, cascade="all, delete-orphan")
    plans: Mapped[list["ResearchPlan"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    confirmations: Mapped[list["PlanConfirmation"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    sources: Mapped[list["Source"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    source_discovery_runs: Mapped[list["SourceDiscoveryRun"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    source_discovery_candidates: Mapped[list["SourceDiscoveryCandidate"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    evidence_items: Mapped[list["Evidence"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    report_drafts: Mapped[list["ReportDraft"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    citation_traces: Mapped[list["CitationTrace"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    review_records: Mapped[list["ReviewRecord"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    human_reviews: Mapped[list["HumanReview"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    export_records: Mapped[list["ExportRecord"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    agent_runs: Mapped[list["AgentRun"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    artifacts: Mapped[list["WorkspaceArtifact"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    knowledge_graphs: Mapped[list["KnowledgeGraph"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    operation_logs: Mapped[list["OperationLog"]] = relationship(back_populates="task", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        kwargs.setdefault("status", TaskStatus.CREATED)
        kwargs.setdefault("report_template", ReportTemplateKey.INDUSTRY_ENTRY)
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.agent_run import AgentRun
from app.models.operation_log import OperationLog
from app.models.plan_confirmation import PlanConfirmation
from app.models.research_plan import ResearchPlan
from app.models.shared_workspace import SharedWorkspace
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
