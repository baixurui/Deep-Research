from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.enums import TaskStatus
from app.schemas.common import SchemaBase


class ResearchTaskCreate(SchemaBase):
    industry_name: str = Field(min_length=1, max_length=255)
    region: str = Field(min_length=1, max_length=255)
    time_range: str = Field(min_length=1, max_length=255)
    research_goal: str = Field(min_length=1, max_length=2000)
    target_audience: str = Field(min_length=1, max_length=255)
    exclusion_scope: str = Field(min_length=1, max_length=2000)
    created_by: str = Field(min_length=1, max_length=255)


class ResearchTaskRead(ResearchTaskCreate):
    task_id: UUID
    workspace_id: UUID | None = None
    status: TaskStatus


class ResearchTaskListItem(SchemaBase):
    task_id: UUID
    workspace_id: UUID | None = None
    industry_name: str
    region: str
    time_range: str
    status: TaskStatus
    created_at: datetime | None = None
