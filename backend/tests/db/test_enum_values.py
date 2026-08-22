from app.models.enums import EvidenceStatus, EvidenceType, SourceStatus, TaskStatus
from app.models.evidence import Evidence
from app.models.research_task import ResearchTask
from app.models.source import Source


def test_task_status_enum_persists_values_not_names():
    column_type = ResearchTask.__table__.c.status.type

    assert column_type.enums == [status.value for status in TaskStatus]


def test_source_status_enum_persists_values_not_names():
    column_type = Source.__table__.c.status.type

    assert column_type.enums == [status.value for status in SourceStatus]


def test_evidence_enums_persist_values_not_names():
    assert Evidence.__table__.c.evidence_type.type.enums == [evidence_type.value for evidence_type in EvidenceType]
    assert Evidence.__table__.c.status.type.enums == [status.value for status in EvidenceStatus]
