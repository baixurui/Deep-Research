from enum import StrEnum


class TaskStatus(StrEnum):
    CREATED = "created"
    PLANNING = "planning"
    WAITING_CONFIRMATION = "waiting_confirmation"
    READY_FOR_INGESTION = "ready_for_ingestion"
    WORKSPACE_INIT_FAILED = "workspace_init_failed"
    NEEDS_HUMAN_CLARIFICATION = "needs_human_clarification"
    BLOCKED_BY_MISSING_INPUT = "blocked_by_missing_input"
    CANCELLED = "cancelled"


class WorkspacePoolStatus(StrEnum):
    EMPTY = "empty"
    READY = "ready"
    ACTIVE = "active"
    BLOCKED = "blocked"


class WorkspaceInitStatus(StrEnum):
    PENDING = "pending"
    INITIALIZING = "initializing"
    READY = "ready"
    FAILED = "failed"


class PlanStatus(StrEnum):
    DRAFT = "draft"
    WAITING_CONFIRMATION = "waiting_confirmation"
    CONFIRMED = "confirmed"
    MODIFIED = "modified"
    TERMINATED = "terminated"
    NEEDS_HUMAN_CLARIFICATION = "needs_human_clarification"
    BLOCKED_BY_MISSING_INPUT = "blocked_by_missing_input"


class ConfirmationAction(StrEnum):
    CONFIRM = "confirm"
    MODIFY = "modify"
    TERMINATE = "terminate"


class AgentRunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkspaceArtifactStatus(StrEnum):
    DRAFT = "draft"
    READY = "ready"
    ARCHIVED = "archived"
