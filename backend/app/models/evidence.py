from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.db.types import SQLiteFriendlyJSONB
from app.models.enums import EvidenceStatus, EvidenceType


def empty_object() -> dict:
    return {}


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (UniqueConstraint("source_id", "fingerprint", name="uq_evidence_source_fingerprint"),)

    evidence_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    source_id: Mapped[UUID] = mapped_column(ForeignKey("sources.source_id", ondelete="CASCADE"), nullable=False)
    evidence_type: Mapped[EvidenceType] = mapped_column(value_enum(EvidenceType, "evidence_type"), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    evidence_text: Mapped[str] = mapped_column(Text, nullable=False)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    metric_name: Mapped[str | None] = mapped_column(String(255))
    value_text: Mapped[str | None] = mapped_column(String(255))
    numeric_value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(64))
    region: Mapped[str | None] = mapped_column(String(255))
    time_range: Mapped[str | None] = mapped_column(String(255))
    source_location: Mapped[str | None] = mapped_column(String(255))
    confidence_score: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[EvidenceStatus] = mapped_column(value_enum(EvidenceStatus, "evidence_status"), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    evidence_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="evidence_items")
    task: Mapped["ResearchTask"] = relationship(back_populates="evidence_items")
    source: Mapped["Source"] = relationship(back_populates="evidence_items")

    def __init__(self, **kwargs):
        kwargs.setdefault("evidence_type", EvidenceType.CLAIM)
        kwargs.setdefault("status", EvidenceStatus.EXTRACTED)
        kwargs.setdefault("confidence_score", 70)
        kwargs.setdefault("evidence_metadata", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.source import Source
