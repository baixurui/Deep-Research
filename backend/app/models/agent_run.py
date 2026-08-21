from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID

from app.db.types import SQLiteFriendlyJSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.models.enums import AgentRunStatus


def empty_object() -> dict:
    return {}


class AgentRun(Base):
    __tablename__ = "agent_runs"

    run_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(255), nullable=False)
    input_summary: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    output_summary: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    status: Mapped[AgentRunStatus] = mapped_column(value_enum(AgentRunStatus, "agent_run_status"), nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    handoff_to: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    task: Mapped["ResearchTask"] = relationship(back_populates="agent_runs")

    def __init__(self, **kwargs):
        kwargs.setdefault("input_summary", empty_object())
        kwargs.setdefault("output_summary", empty_object())
        kwargs.setdefault("status", AgentRunStatus.PENDING)
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.research_task import ResearchTask
