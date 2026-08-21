from datetime import datetime
from uuid import UUID

from app.models.enums import WorkspaceInitStatus, WorkspacePoolStatus
from app.schemas.common import SchemaBase


class SharedWorkspaceRead(SchemaBase):
    workspace_id: UUID
    task_id: UUID
    pool_statuses: dict[str, str]
    source_pool_status: WorkspacePoolStatus
    evidence_pool_status: WorkspacePoolStatus
    draft_pool_status: WorkspacePoolStatus
    chart_pool_status: WorkspacePoolStatus
    review_record_status: WorkspacePoolStatus
    init_status: WorkspaceInitStatus
    failure_reason: str | None = None
    created_at: datetime
    updated_at: datetime
