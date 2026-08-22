from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.db.types import SQLiteFriendlyJSONB
from app.models.enums import ExportFormat, ExportStatus


def empty_list() -> list:
    return []


def empty_object() -> dict:
    return {}


class ExportRecord(Base):
    __tablename__ = "export_records"

    export_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    draft_id: Mapped[UUID] = mapped_column(ForeignKey("report_drafts.draft_id", ondelete="CASCADE"), nullable=False)
    quality_review_id: Mapped[UUID | None] = mapped_column(ForeignKey("review_records.review_id", ondelete="SET NULL"))
    human_review_id: Mapped[UUID | None] = mapped_column(ForeignKey("human_review_records.revision_id", ondelete="SET NULL"))
    status: Mapped[ExportStatus] = mapped_column(value_enum(ExportStatus, "export_status"), nullable=False)
    export_format: Mapped[ExportFormat] = mapped_column(value_enum(ExportFormat, "export_format"), nullable=False)
    package_path: Mapped[str | None] = mapped_column(Text)
    package_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    package_checksum: Mapped[str | None] = mapped_column(String(64))
    manifest: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    included_artifacts: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    export_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="export_records")
    task: Mapped["ResearchTask"] = relationship(back_populates="export_records")
    draft: Mapped["ReportDraft"] = relationship(back_populates="export_records")
    quality_review: Mapped["ReviewRecord | None"] = relationship(back_populates="export_records")
    human_review: Mapped["HumanReview | None"] = relationship(back_populates="export_records")

    def __init__(self, **kwargs):
        kwargs.setdefault("status", ExportStatus.READY)
        kwargs.setdefault("export_format", ExportFormat.MARKDOWN_ZIP)
        kwargs.setdefault("package_size_bytes", 0)
        kwargs.setdefault("manifest", empty_object())
        kwargs.setdefault("included_artifacts", empty_list())
        kwargs.setdefault("export_metadata", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.human_review import HumanReview
from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.review_record import ReviewRecord
from app.models.shared_workspace import SharedWorkspace
