from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator

from app.models.enums import (
    LicenseStatus,
    ReportTemplateKey,
    SourceDiscoveryCandidateStatus,
    SourceDiscoveryProvider,
    SourceDiscoveryRunStatus,
    SourceTier,
    SourceType,
)
from app.schemas.common import SchemaBase
from app.schemas.source import SourceIngestionResult


class SourceDiscoveryRequest(SchemaBase):
    query: str = Field(min_length=2, max_length=500)
    freshness: str | None = Field(default=None, max_length=64)
    count: int = Field(default=10, ge=1, le=20)
    summary: bool = True
    created_by: str = Field(default="local-user", min_length=1, max_length=255)

    @field_validator("freshness")
    @classmethod
    def validate_freshness(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        allowed = {"oneDay", "oneWeek", "oneMonth", "oneYear", "noLimit"}
        if value not in allowed:
            raise ValueError("freshness 只支持 oneDay、oneWeek、oneMonth、oneYear 或 noLimit")
        return value


class SourceDiscoveryCandidateRead(SchemaBase):
    candidate_id: UUID
    run_id: UUID
    workspace_id: UUID
    task_id: UUID
    source_id: UUID | None = None
    status: SourceDiscoveryCandidateStatus
    title: str
    url: str
    normalized_url: str
    site_name: str | None = None
    snippet: str | None = None
    summary: str | None = None
    published_at: datetime | None = None
    rank: int
    score: int
    source_tier_hint: SourceTier
    license_status_hint: LicenseStatus
    import_error: str | None = None
    raw_candidate: dict
    metadata: dict = Field(validation_alias="candidate_metadata")
    created_by: str
    created_at: datetime
    updated_at: datetime


class SourceDiscoveryRunRead(SchemaBase):
    run_id: UUID
    workspace_id: UUID
    task_id: UUID
    provider: SourceDiscoveryProvider
    status: SourceDiscoveryRunStatus
    query: str
    freshness: str | None = None
    requested_count: int
    returned_count: int
    imported_count: int
    failed_count: int
    search_summary: str | None = None
    metadata: dict = Field(validation_alias="run_metadata")
    created_by: str
    created_at: datetime
    updated_at: datetime


class SourceDiscoveryResult(SchemaBase):
    task_id: UUID
    run: SourceDiscoveryRunRead
    candidates: list[SourceDiscoveryCandidateRead]


class SourceDiscoverySuggestionRead(SchemaBase):
    task_id: UUID
    report_template: ReportTemplateKey
    template_name: str
    template_version: str
    suggested_query: str
    query_examples: list[str]
    recommended_subjects: list[str]
    template_terms: list[str]
    source_priorities: list[str]
    boost_domains: list[str]
    boost_queries: list[str]
    search_focus: str


class SourceDiscoveryImportItem(SchemaBase):
    candidate_id: UUID
    source_type: SourceType = SourceType.URL
    license_status: LicenseStatus | None = None
    tier: SourceTier | None = None
    quality_confirmed: bool = False

    @field_validator("source_type")
    @classmethod
    def validate_source_type(cls, value: SourceType) -> SourceType:
        if value not in {SourceType.URL, SourceType.WHITELIST, SourceType.OFFICIAL_API, SourceType.AUTHORIZED_DATABASE}:
            raise ValueError("发现来源导入只支持 url、whitelist、official_api 或 authorized_database")
        return value


class SourceDiscoveryImportRequest(SchemaBase):
    candidates: list[SourceDiscoveryImportItem] = Field(min_length=1, max_length=20)
    created_by: str = Field(default="local-user", min_length=1, max_length=255)


class SourceDiscoveryImportResult(SchemaBase):
    task_id: UUID
    imported_count: int
    duplicate_count: int
    failed_count: int
    results: list[SourceIngestionResult]
    candidates: list[SourceDiscoveryCandidateRead]
