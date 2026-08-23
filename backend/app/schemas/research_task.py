from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.models.enums import (
    ExportFormat,
    ExportStatus,
    PlanStatus,
    QualityReviewStatus,
    ReportDraftStatus,
    ReportTemplateKey,
    TaskStatus,
    WorkspaceInitStatus,
    WorkspacePoolStatus,
)
from app.schemas.common import SchemaBase


class ResearchTaskCreate(SchemaBase):
    industry_name: str = Field(min_length=1, max_length=255)
    region: str = Field(min_length=1, max_length=255)
    time_range: str = Field(min_length=1, max_length=255)
    research_goal: str = Field(min_length=1, max_length=2000)
    target_audience: str = Field(min_length=1, max_length=255)
    exclusion_scope: str = Field(min_length=1, max_length=2000)
    report_template: ReportTemplateKey = ReportTemplateKey.INDUSTRY_ENTRY
    created_by: str = Field(min_length=1, max_length=255)


class ResearchTaskRead(ResearchTaskCreate):
    task_id: UUID
    workspace_id: UUID | None = None
    status: TaskStatus


class ResearchTaskDeleteResult(SchemaBase):
    task_id: UUID
    status: Literal["deleted"] = "deleted"
    message: str = "research task permanently deleted"


class ResearchTaskListItem(SchemaBase):
    task_id: UUID
    workspace_id: UUID | None = None
    industry_name: str
    region: str
    time_range: str
    report_template: ReportTemplateKey
    status: TaskStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None
    workflow_summary: "ResearchTaskWorkflowSummary"


class TaskWorkflowCounts(SchemaBase):
    source_count: int = 0
    ready_source_count: int = 0
    evidence_count: int = 0
    draft_count: int = 0
    chart_count: int = 0
    citation_count: int = 0
    quality_review_count: int = 0
    export_count: int = 0
    agent_run_count: int = 0


class TaskLatestObjects(SchemaBase):
    plan_id: UUID | None = None
    plan_status: PlanStatus | None = None
    draft_id: UUID | None = None
    draft_version: int | None = None
    draft_status: ReportDraftStatus | None = None
    quality_review_id: UUID | None = None
    quality_review_status: QualityReviewStatus | None = None
    quality_score: int | None = None
    export_id: UUID | None = None
    export_format: ExportFormat | None = None
    export_status: ExportStatus | None = None


class TaskWorkspaceSummary(SchemaBase):
    init_status: WorkspaceInitStatus | None = None
    source_pool_status: WorkspacePoolStatus | None = None
    evidence_pool_status: WorkspacePoolStatus | None = None
    draft_pool_status: WorkspacePoolStatus | None = None
    chart_pool_status: WorkspacePoolStatus | None = None
    review_record_status: WorkspacePoolStatus | None = None


class TaskNextStep(SchemaBase):
    key: str
    label: str
    description: str
    target: str
    target_id: UUID | None = None
    blocked: bool = False


class ResearchTaskWorkflowSummary(SchemaBase):
    stage: str
    stage_label: str
    progress_percent: int
    workspace: TaskWorkspaceSummary
    counts: TaskWorkflowCounts
    latest: TaskLatestObjects
    next_step: TaskNextStep
