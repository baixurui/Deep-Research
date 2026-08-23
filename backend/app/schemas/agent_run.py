from datetime import datetime
from uuid import UUID

from app.models.enums import AgentRunStatus
from app.schemas.common import SchemaBase


class AgentRunRead(SchemaBase):
    run_id: UUID
    task_id: UUID
    agent_id: str
    input_summary: dict
    output_summary: dict
    status: AgentRunStatus
    failure_reason: str | None = None
    handoff_to: str | None = None
    created_at: datetime
    updated_at: datetime
