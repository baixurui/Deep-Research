from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.enums import CitationSupportStatus
from app.schemas.common import SchemaBase


class CitationTraceRead(SchemaBase):
    citation_id: UUID
    workspace_id: UUID
    task_id: UUID
    draft_id: UUID
    evidence_id: UUID | None = None
    source_id: UUID | None = None
    citation_key: str
    citation_label: str
    section_id: str
    section_title: str
    claim_id: str
    claim_type: str
    claim_text: str
    claim_status: str
    support_status: CitationSupportStatus
    support_score: int
    support_reason: str
    quote_excerpt: str | None = None
    source_location: str | None = None
    source_name: str | None = None
    source_url: str | None = None
    source_snapshot: dict
    evidence_snapshot: dict
    metadata: dict = Field(validation_alias="trace_metadata")
    sort_order: int
    created_by: str
    created_at: datetime
    updated_at: datetime


class CitationTraceGenerateRequest(SchemaBase):
    force: bool = False
    created_by: str = Field(default="local-user", min_length=1, max_length=255)


class CitationTraceGenerationResult(SchemaBase):
    task_id: UUID
    draft_id: UUID
    created: bool
    citation_count: int
    claim_count: int
    cited_claim_count: int
    direct_support_count: int
    weak_support_count: int
    missing_evidence_count: int
    source_unavailable_count: int
    citation_coverage_percent: int
    direct_support_percent: int
    traces: list[CitationTraceRead]
