from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.db.types import SQLiteFriendlyJSONB
from app.models.enums import SourceDiscoveryCandidateStatus, SourceDiscoveryProvider, SourceDiscoveryRunStatus


def empty_list() -> list:
    return []


def empty_object() -> dict:
    return {}


class SourceDiscoveryRun(Base):
    __tablename__ = "source_discovery_runs"

    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[SourceDiscoveryProvider] = mapped_column(value_enum(SourceDiscoveryProvider, "source_discovery_provider"), nullable=False)
    status: Mapped[SourceDiscoveryRunStatus] = mapped_column(value_enum(SourceDiscoveryRunStatus, "source_discovery_run_status"), nullable=False)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    freshness: Mapped[str | None] = mapped_column(String(64))
    requested_count: Mapped[int] = mapped_column(Integer, nullable=False)
    returned_count: Mapped[int] = mapped_column(Integer, nullable=False)
    imported_count: Mapped[int] = mapped_column(Integer, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False)
    search_summary: Mapped[str | None] = mapped_column(Text)
    raw_response: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    run_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="source_discovery_runs")
    task: Mapped["ResearchTask"] = relationship(back_populates="source_discovery_runs")
    candidates: Mapped[list["SourceDiscoveryCandidate"]] = relationship(back_populates="run", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        kwargs.setdefault("provider", SourceDiscoveryProvider.BOCHA)
        kwargs.setdefault("status", SourceDiscoveryRunStatus.COMPLETED)
        kwargs.setdefault("requested_count", 10)
        kwargs.setdefault("returned_count", 0)
        kwargs.setdefault("imported_count", 0)
        kwargs.setdefault("failed_count", 0)
        kwargs.setdefault("raw_response", empty_object())
        kwargs.setdefault("run_metadata", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


class SourceDiscoveryCandidate(Base):
    __tablename__ = "source_discovery_candidates"
    __table_args__ = (UniqueConstraint("task_id", "normalized_url", name="uq_source_discovery_candidates_task_normalized_url"),)

    candidate_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("source_discovery_runs.run_id", ondelete="CASCADE"), nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    source_id: Mapped[UUID | None] = mapped_column(ForeignKey("sources.source_id", ondelete="SET NULL"))
    status: Mapped[SourceDiscoveryCandidateStatus] = mapped_column(
        value_enum(SourceDiscoveryCandidateStatus, "source_discovery_candidate_status"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_url: Mapped[str] = mapped_column(String(2000), nullable=False)
    site_name: Mapped[str | None] = mapped_column(String(255))
    snippet: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    source_tier_hint: Mapped[str] = mapped_column(String(32), nullable=False)
    license_status_hint: Mapped[str] = mapped_column(String(32), nullable=False)
    import_error: Mapped[str | None] = mapped_column(Text)
    raw_candidate: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    candidate_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    run: Mapped["SourceDiscoveryRun"] = relationship(back_populates="candidates")
    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="source_discovery_candidates")
    task: Mapped["ResearchTask"] = relationship(back_populates="source_discovery_candidates")
    source: Mapped["Source | None"] = relationship(back_populates="discovery_candidates")

    def __init__(self, **kwargs):
        kwargs.setdefault("status", SourceDiscoveryCandidateStatus.CANDIDATE)
        kwargs.setdefault("rank", 0)
        kwargs.setdefault("score", 0)
        kwargs.setdefault("source_tier_hint", "tier_3")
        kwargs.setdefault("license_status_hint", "public")
        kwargs.setdefault("raw_candidate", empty_object())
        kwargs.setdefault("candidate_metadata", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.source import Source
