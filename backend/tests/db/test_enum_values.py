from app.models.agent_run import AgentRun
from app.models.citation_trace import CitationTrace
from app.models.enums import (
    AgentRunStatus,
    CitationSupportStatus,
    EvidenceStatus,
    EvidenceType,
    ExportFormat,
    ExportStatus,
    HumanReviewRevisionMode,
    HumanReviewStatus,
    QualityReviewStatus,
    ReportDraftStatus,
    ReportTemplateKey,
    SourceStatus,
    TaskStatus,
    SourceDiscoveryCandidateStatus,
    SourceDiscoveryProvider,
    SourceDiscoveryRunStatus,
)
from app.models.evidence import Evidence
from app.models.export_record import ExportRecord
from app.models.human_review import HumanReview
from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.review_record import ReviewRecord
from app.models.source import Source
from app.models.source_discovery import SourceDiscoveryCandidate, SourceDiscoveryRun


def test_task_status_enum_persists_values_not_names():
    column_type = ResearchTask.__table__.c.status.type

    assert column_type.enums == [status.value for status in TaskStatus]


def test_report_template_enum_persists_values_not_names():
    column_type = ResearchTask.__table__.c.report_template.type

    assert column_type.enums == [template.value for template in ReportTemplateKey]


def test_agent_run_status_enum_persists_values_not_names():
    column_type = AgentRun.__table__.c.status.type

    assert column_type.enums == [status.value for status in AgentRunStatus]


def test_source_status_enum_persists_values_not_names():
    column_type = Source.__table__.c.status.type

    assert column_type.enums == [status.value for status in SourceStatus]


def test_source_discovery_enums_persist_values_not_names():
    assert SourceDiscoveryRun.__table__.c.provider.type.enums == [provider.value for provider in SourceDiscoveryProvider]
    assert SourceDiscoveryRun.__table__.c.status.type.enums == [status.value for status in SourceDiscoveryRunStatus]
    assert SourceDiscoveryCandidate.__table__.c.status.type.enums == [status.value for status in SourceDiscoveryCandidateStatus]


def test_evidence_enums_persist_values_not_names():
    assert Evidence.__table__.c.evidence_type.type.enums == [evidence_type.value for evidence_type in EvidenceType]
    assert Evidence.__table__.c.status.type.enums == [status.value for status in EvidenceStatus]


def test_report_draft_status_enum_persists_values_not_names():
    assert ReportDraft.__table__.c.status.type.enums == [status.value for status in ReportDraftStatus]


def test_citation_support_status_enum_persists_values_not_names():
    assert CitationTrace.__table__.c.support_status.type.enums == [status.value for status in CitationSupportStatus]


def test_quality_review_status_enum_persists_values_not_names():
    assert ReviewRecord.__table__.c.status.type.enums == [status.value for status in QualityReviewStatus]


def test_human_review_enums_persist_values_not_names():
    assert HumanReview.__table__.c.status.type.enums == [status.value for status in HumanReviewStatus]
    assert HumanReview.__table__.c.revision_mode.type.enums == [mode.value for mode in HumanReviewRevisionMode]


def test_export_enums_persist_values_not_names():
    assert ExportRecord.__table__.c.status.type.enums == [status.value for status in ExportStatus]
    assert ExportRecord.__table__.c.export_format.type.enums == [export_format.value for export_format in ExportFormat]
