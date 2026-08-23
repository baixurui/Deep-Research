from enum import StrEnum
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

from app.models.enums import (
    AgentRunStatus,
    AccessMethod,
    CitationSupportStatus,
    ConfirmationAction,
    EvidenceStatus,
    EvidenceType,
    ExportFormat,
    ExportStatus,
    HumanReviewRevisionMode,
    HumanReviewStatus,
    LicenseStatus,
    PlanStatus,
    QualityReviewStatus,
    ReportDraftStatus,
    ReportTemplateKey,
    SourceStatus,
    SourceTier,
    SourceType,
    SourceDiscoveryCandidateStatus,
    SourceDiscoveryProvider,
    SourceDiscoveryRunStatus,
    TaskStatus,
    WorkspaceArtifactStatus,
    WorkspaceInitStatus,
    WorkspacePoolStatus,
)


class SchemaBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ResponseDataType(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


ResponseData = TypeVar("ResponseData")


class ResponseEnvelope(BaseModel, Generic[ResponseData]):
    data: ResponseData


__all__ = [
    "AgentRunStatus",
    "AccessMethod",
    "CitationSupportStatus",
    "ConfirmationAction",
    "EvidenceStatus",
    "EvidenceType",
    "ExportFormat",
    "ExportStatus",
    "HumanReviewRevisionMode",
    "HumanReviewStatus",
    "LicenseStatus",
    "PlanStatus",
    "QualityReviewStatus",
    "ReportDraftStatus",
    "ReportTemplateKey",
    "SchemaBase",
    "SourceStatus",
    "SourceTier",
    "SourceType",
    "SourceDiscoveryCandidateStatus",
    "SourceDiscoveryProvider",
    "SourceDiscoveryRunStatus",
    "TaskStatus",
    "WorkspaceArtifactStatus",
    "WorkspaceInitStatus",
    "WorkspacePoolStatus",
]
