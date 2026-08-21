from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID

from app.db.types import SQLiteFriendlyJSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def empty_object() -> dict:
    return {}


class OperationLog(Base):
    __tablename__ = "operation_logs"

    log_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(255), nullable=False)
    action: Mapped[str] = mapped_column(String(255), nullable=False)
    target_type: Mapped[str] = mapped_column(String(255), nullable=False)
    target_id: Mapped[str | None] = mapped_column(String(255))
    details: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    task: Mapped["ResearchTask"] = relationship(back_populates="operation_logs")

    def __init__(self, **kwargs):
        kwargs.setdefault("details", empty_object())
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.research_task import ResearchTask
