from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.enums import ReportDraftStatus
from app.schemas.common import SchemaBase


class DraftClaimRead(SchemaBase):
    claim_id: str
    claim_type: str
    claim_text: str
    confidence: int
    status: str
    evidence_ids: list[UUID] = Field(default_factory=list)


class DraftSectionRead(SchemaBase):
    section_id: str
    title: str
    status: str
    summary: str
    evidence_ids: list[UUID] = Field(default_factory=list)
    claims: list[DraftClaimRead] = Field(default_factory=list)
    missing_evidence_note: str | None = None
    template_subjects: list[str] = Field(default_factory=list)
    min_evidence: int | None = None


class DraftChartSuggestionRead(SchemaBase):
    chart_id: str
    chart_type: str
    title: str
    status: str
    description: str
    evidence_ids: list[UUID] = Field(default_factory=list)
    data_points: list[dict] = Field(default_factory=list)
    interpretation: dict = Field(default_factory=dict)
    artifact_id: UUID | None = None
    asset_path: str | None = None
    data_path: str | None = None
    asset_checksum: str | None = None
    data_checksum: str | None = None
    preview_url: str | None = None
    data_url: str | None = None
    generated_at: str | None = None
    unit: str | None = None
    region: str | None = None
    time_range: str | None = None
    report_template: str | None = None


class ReportDraftRead(SchemaBase):
    draft_id: UUID
    workspace_id: UUID
    task_id: UUID
    version: int
    title: str
    status: ReportDraftStatus
    markdown: str
    sections: list[DraftSectionRead]
    evidence_ids: list[UUID]
    chart_suggestions: list[DraftChartSuggestionRead]
    coverage: dict
    metadata: dict = Field(validation_alias="draft_metadata")
    created_by: str
    created_at: datetime
    updated_at: datetime


class ReportDraftGenerateRequest(SchemaBase):
    force: bool = False
    created_by: str = Field(default="local-user", min_length=1, max_length=255)
    max_evidence_per_section: int = Field(default=5, ge=1, le=12)


class ReportDraftGenerationResult(SchemaBase):
    task_id: UUID
    created: bool
    evidence_count: int
    sections_ready_count: int
    sections_needing_evidence_count: int
    chart_count: int
    draft: ReportDraftRead
