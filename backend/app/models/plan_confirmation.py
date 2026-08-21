from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import value_enum
from app.models.enums import ConfirmationAction


class PlanConfirmation(Base):
    __tablename__ = "plan_confirmations"

    confirmation_id: Mapped[UUID] = mapped_column(PostgreSQLUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(ForeignKey("research_tasks.task_id", ondelete="CASCADE"), nullable=False)
    plan_id: Mapped[UUID] = mapped_column(ForeignKey("research_plans.plan_id", ondelete="CASCADE"), nullable=False)
    action: Mapped[ConfirmationAction] = mapped_column(value_enum(ConfirmationAction, "confirmation_action"), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    confirmed_by: Mapped[str] = mapped_column(String(255), nullable=False)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    task: Mapped["ResearchTask"] = relationship(back_populates="confirmations")
    plan: Mapped["ResearchPlan"] = relationship(back_populates="confirmations")


from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
