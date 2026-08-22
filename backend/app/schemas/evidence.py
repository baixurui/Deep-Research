from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.enums import EvidenceStatus, EvidenceType
from app.schemas.common import SchemaBase


class EvidenceRead(SchemaBase):
    evidence_id: UUID
    workspace_id: UUID
    task_id: UUID
    source_id: UUID
    evidence_type: EvidenceType
    subject: str
    evidence_text: str
    quote: str
    metric_name: str | None = None
    value_text: str | None = None
    numeric_value: float | None = None
    unit: str | None = None
    region: str | None = None
    time_range: str | None = None
    source_location: str | None = None
    confidence_score: int
    status: EvidenceStatus
    fingerprint: str
    metadata: dict = Field(validation_alias="evidence_metadata")
    created_by: str
    created_at: datetime
    updated_at: datetime


class EvidenceExtractRequest(SchemaBase):
    source_ids: list[UUID] | None = Field(default=None, max_length=50)
    force: bool = False
    created_by: str = Field(default="local-user", min_length=1, max_length=255)


class EvidenceExtractionResult(SchemaBase):
    task_id: UUID
    evidence_count: int
    created_count: int
    skipped_count: int
    sources_scanned: int
    sources_without_text: int
    evidence: list[EvidenceRead]
