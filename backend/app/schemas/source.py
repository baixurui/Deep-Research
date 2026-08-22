from datetime import datetime
from uuid import UUID

from pydantic import Field, HttpUrl, field_validator

from app.models.enums import AccessMethod, LicenseStatus, SourceStatus, SourceTier, SourceType
from app.schemas.common import SchemaBase


class SourceUrlCreate(SchemaBase):
    source_url: HttpUrl
    source_type: SourceType = SourceType.URL
    source_name: str | None = Field(default=None, max_length=255)
    publisher: str | None = Field(default=None, max_length=255)
    published_at: datetime | None = None
    license_status: LicenseStatus = LicenseStatus.PUBLIC
    tier: SourceTier | None = None
    description: str | None = Field(default=None, max_length=2000)
    created_by: str = Field(default="local-user", min_length=1, max_length=255)

    @field_validator("source_type")
    @classmethod
    def validate_url_source_type(cls, value: SourceType) -> SourceType:
        if value not in {SourceType.URL, SourceType.WHITELIST, SourceType.OFFICIAL_API, SourceType.AUTHORIZED_DATABASE}:
            raise ValueError("URL 接入只支持 url、whitelist、official_api 或 authorized_database")
        return value


class SourceBatchCreate(SchemaBase):
    sources: list[SourceUrlCreate] = Field(min_length=1, max_length=20)


class SourceRead(SchemaBase):
    source_id: UUID
    task_id: UUID
    workspace_id: UUID
    source_type: SourceType
    source_name: str
    source_url: str | None = None
    normalized_url: str | None = None
    publisher: str | None = None
    published_at: datetime | None = None
    collected_at: datetime
    latest_collected_at: datetime
    license_status: LicenseStatus
    access_method: AccessMethod
    checksum: str | None = None
    tier: SourceTier
    status: SourceStatus
    failure_reason: str | None = None
    description: str | None = None
    duplicate_count: int
    metadata: dict = Field(validation_alias="source_metadata")
    created_by: str
    created_at: datetime
    updated_at: datetime


class SourceIngestionResult(SchemaBase):
    source: SourceRead
    artifact_ids: list[UUID] = Field(default_factory=list)
    duplicate_of_source_id: UUID | None = None


class SourceBatchResult(SchemaBase):
    results: list[SourceIngestionResult]


class SourcePolicy(SchemaBase):
    key: str
    name: str
    domains: list[str]
    publisher: str
    tier: SourceTier
    license_status: LicenseStatus


class SourcePolicyRead(SchemaBase):
    supported_file_types: list[str]
    max_file_size_mb: int
    max_task_upload_mb: int
    blocked_url_keywords: list[str]
    whitelist_sources: list[SourcePolicy]
