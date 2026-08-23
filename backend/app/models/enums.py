from enum import StrEnum


class TaskStatus(StrEnum):
    CREATED = "created"
    PLANNING = "planning"
    WAITING_CONFIRMATION = "waiting_confirmation"
    READY_FOR_INGESTION = "ready_for_ingestion"
    INGESTING = "ingesting"
    WORKSPACE_INIT_FAILED = "workspace_init_failed"
    NEEDS_HUMAN_CLARIFICATION = "needs_human_clarification"
    BLOCKED_BY_MISSING_INPUT = "blocked_by_missing_input"
    CANCELLED = "cancelled"


class ReportTemplateKey(StrEnum):
    INDUSTRY_ENTRY = "industry_entry"
    COMPETITIVE_SCAN = "competitive_scan"
    POLICY_IMPACT = "policy_impact"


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


class SourceType(StrEnum):
    URL = "url"
    WHITELIST = "whitelist"
    FILE = "file"
    OFFICIAL_API = "official_api"
    AUTHORIZED_DATABASE = "authorized_database"


class LicenseStatus(StrEnum):
    PUBLIC = "public"
    AUTHORIZED = "authorized"
    USER_UPLOADED = "user_uploaded"
    UNKNOWN = "unknown"
    RESTRICTED = "restricted"


class AccessMethod(StrEnum):
    WEB_FETCH = "web_fetch"
    UPLOAD = "upload"
    API = "api"
    MANUAL = "manual"
    DOWNLOAD = "download"


class SourceTier(StrEnum):
    TIER_1 = "tier_1"
    TIER_2 = "tier_2"
    TIER_3 = "tier_3"
    TIER_4 = "tier_4"


class SourceStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    DUPLICATE = "duplicate"
    BLOCKED = "blocked"
    FAILED = "failed"


class SourceDiscoveryProvider(StrEnum):
    BOCHA = "bocha"


class SourceDiscoveryRunStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"


class SourceDiscoveryCandidateStatus(StrEnum):
    CANDIDATE = "candidate"
    IMPORTED = "imported"
    DUPLICATE = "duplicate"
    BLOCKED = "blocked"
    FAILED = "failed"
    SKIPPED = "skipped"


class EvidenceType(StrEnum):
    CLAIM = "claim"
    METRIC = "metric"
    TABLE_ROW = "table_row"
    QUOTE = "quote"


class EvidenceStatus(StrEnum):
    EXTRACTED = "extracted"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class ReportDraftStatus(StrEnum):
    DRAFT = "draft"
    READY = "ready"
    NEEDS_EVIDENCE = "needs_evidence"
    FAILED = "failed"


class CitationSupportStatus(StrEnum):
    DIRECT_SUPPORT = "direct_support"
    WEAK_SUPPORT = "weak_support"
    MISSING_EVIDENCE = "missing_evidence"
    SOURCE_UNAVAILABLE = "source_unavailable"


class QualityReviewStatus(StrEnum):
    PASSED = "passed"
    NEEDS_REVISION = "needs_revision"
    BLOCKED = "blocked"


class HumanReviewStatus(StrEnum):
    APPLIED = "applied"
    REJECTED = "rejected"


class HumanReviewRevisionMode(StrEnum):
    SECTION_RERUN = "section_rerun"
    MANUAL_EDIT = "manual_edit"
    MIXED = "mixed"


class ExportFormat(StrEnum):
    MARKDOWN_ZIP = "markdown_zip"
    DOCX_ZIP = "docx_zip"
    PDF_ZIP = "pdf_zip"
    PPTX_ZIP = "pptx_zip"


class ExportStatus(StrEnum):
    READY = "ready"
    FAILED = "failed"
