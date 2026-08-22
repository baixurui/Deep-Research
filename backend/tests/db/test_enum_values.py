from app.models.enums import SourceStatus, TaskStatus
from app.models.research_task import ResearchTask
from app.models.source import Source


def test_task_status_enum_persists_values_not_names():
    column_type = ResearchTask.__table__.c.status.type

    assert column_type.enums == [status.value for status in TaskStatus]


def test_source_status_enum_persists_values_not_names():
    column_type = Source.__table__.c.status.type

    assert column_type.enums == [status.value for status in SourceStatus]
