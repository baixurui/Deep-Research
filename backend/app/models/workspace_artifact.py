from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID

from app.db.types import SQLiteFriendlyJSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.models.enums import WorkspaceArtifactStatus


def empty_object() -> dict:
    return {}


class WorkspaceArtifact(Base):
    __tablename__ = "workspace_artifacts"

    artifact_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("shared_workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    artifact_type: Mapped[str] = mapped_column(String(255), nullable=False)
    owner_agent_id: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[WorkspaceArtifactStatus] = mapped_column(value_enum(WorkspaceArtifactStatus, "workspace_artifact_status"), nullable=False)
    artifact_metadata: Mapped[dict] = mapped_column("metadata", SQLiteFriendlyJSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    workspace: Mapped["SharedWorkspace"] = relationship(back_populates="artifacts")
    task: Mapped["ResearchTask"] = relationship(back_populates="artifacts")

    def __init__(self, **kwargs):
        kwargs.setdefault("artifact_metadata", empty_object())
        kwargs.setdefault("status", WorkspaceArtifactStatus.DRAFT)
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
