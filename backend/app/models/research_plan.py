from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID

from app.db.types import SQLiteFriendlyJSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.models.enums import PlanStatus


def empty_list() -> list:
    return []


def empty_object() -> dict:
    return {}


class ResearchPlan(Base):
    __tablename__ = "research_plans"

    plan_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    hypotheses: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    outline: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    agent_split: Mapped[dict] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    stage_plan: Mapped[list] = mapped_column(SQLiteFriendlyJSONB(), nullable=False)
    status: Mapped[PlanStatus] = mapped_column(value_enum(PlanStatus, "plan_status"), nullable=False)
    handoff_to: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    task: Mapped["ResearchTask"] = relationship(back_populates="plans")
    confirmations: Mapped[list["PlanConfirmation"]] = relationship(back_populates="plan", cascade="all, delete-orphan")

    def __init__(self, **kwargs):
        kwargs.setdefault("hypotheses", empty_list())
        kwargs.setdefault("outline", empty_object())
        kwargs.setdefault("agent_split", empty_object())
        kwargs.setdefault("stage_plan", empty_list())
        kwargs.setdefault("status", PlanStatus.DRAFT)
        for key, value in kwargs.items():
            setattr(self, key, value)


from app.models.plan_confirmation import PlanConfirmation
from app.models.research_task import ResearchTask
