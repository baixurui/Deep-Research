from enum import StrEnum
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

from app.models.enums import (
    AgentRunStatus,
    AccessMethod,
    ConfirmationAction,
    EvidenceStatus,
    EvidenceType,
    LicenseStatus,
    PlanStatus,
    SourceStatus,
    SourceTier,
    SourceType,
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
    "ConfirmationAction",
    "EvidenceStatus",
    "EvidenceType",
    "LicenseStatus",
    "PlanStatus",
    "SchemaBase",
    "SourceStatus",
    "SourceTier",
    "SourceType",
    "TaskStatus",
    "WorkspaceArtifactStatus",
    "WorkspaceInitStatus",
    "WorkspacePoolStatus",
]
