from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.enums import ExportFormat, ExportStatus
from app.schemas.common import SchemaBase


class ReportExportRead(SchemaBase):
    export_id: UUID
    workspace_id: UUID
    task_id: UUID
    draft_id: UUID
    quality_review_id: UUID | None = None
    human_review_id: UUID | None = None
    status: ExportStatus
    export_format: ExportFormat
    package_path: str | None = None
    package_size_bytes: int
    package_checksum: str | None = None
    manifest: dict
    included_artifacts: list[dict]
    metadata: dict = Field(validation_alias="export_metadata")
    download_url: str | None = None
    created_by: str
    created_at: datetime
    updated_at: datetime


class ReportExportCreateRequest(SchemaBase):
    created_by: str = Field(default="local-user", min_length=1, max_length=255)
    export_format: ExportFormat = ExportFormat.MARKDOWN_ZIP
    require_quality_passed: bool = True
    include_citations: bool = True
    include_quality_review: bool = True
    include_human_review: bool = True
    include_evidence: bool = True
    include_sources: bool = True
    include_evidence_map: bool = True
    include_knowledge_graph: bool = True


class ReportExportCreateResult(SchemaBase):
    task_id: UUID
    draft_id: UUID
    created: bool
    export: ReportExportRead
