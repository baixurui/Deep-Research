from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.db.types import SQLiteFriendlyJSONB
from app.models.enums import AccessMethod, LicenseStatus, SourceStatus, SourceTier, SourceType


def empty_object() -> dict:
    return {}


class Source(Base):
    __tablename__ = "sources"

    source_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    source_type: Mapped[SourceType] = mapped_column(value_enum(SourceType, "source_type"), nullable=False)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text)
    normalized_url: Mapped[str | None] = mapped_column(String(2000))
    publisher: Mapped[str | None] = mapped_column(String(255))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    latest_collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    license_status: Mapped[LicenseStatus] = mapped_column(value_enum(LicenseStatus, "license_status"), nullable=False)
    access_method: Mapped[AccessMethod] = mapped_column(value_enum(AccessMethod, "access_method"), nullable=False)
    checksum: Mapped[str | None] = mapped_column(String(128))
    tier: Mapped[SourceTier] = mapped_column(value_enum(SourceTier, "source_tier"), nullable=False)
    status: Mapped[SourceStatus] = mapped_column(value_enum(SourceStatus, "source_status"), nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="sources")
    task: Mapped["ResearchTask"] = relationship(back_populates="sources")
    evidence_items: Mapped[list["Evidence"]] = relationship(back_populates="source", cascade="all, delete-orphan")
    discovery_candidates: Mapped[list["SourceDiscoveryCandidate"]] = relationship(back_populates="source")

    def __init__(self, **kwargs):
        kwargs.setdefault("source_metadata", empty_object())
        kwargs.setdefault("status", SourceStatus.PENDING)
        kwargs.setdefault("duplicate_count", 0)
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.evidence import Evidence
from app.models.source_discovery import SourceDiscoveryCandidate
