from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.enums import ConfirmationAction, PlanStatus, TaskStatus
from app.schemas.common import SchemaBase


class ResearchPlanCreate(SchemaBase):
    task_id: UUID
    hypotheses: list[dict] = Field(default_factory=list)
    outline: dict = Field(default_factory=dict)
    agent_split: dict = Field(default_factory=dict)
    stage_plan: list = Field(default_factory=list)
    handoff_to: str | None = None


class ResearchPlanRead(ResearchPlanCreate):
    plan_id: UUID
    status: PlanStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PlanConfirmationRequest(SchemaBase):
    action: ConfirmationAction
    comment: str | None = None
    confirmed_by: str = Field(min_length=1, max_length=255)


class PlanConfirmationRead(PlanConfirmationRequest):
    confirmation_id: UUID
    task_id: UUID
    plan_id: UUID
    next_status: TaskStatus | None = None
    confirmed_at: datetime | None = None


PlanConfirmationCreate = PlanConfirmationRequest
