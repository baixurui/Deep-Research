from uuid import UUID

from app.schemas.common import SchemaBase


class EvidenceMapNodeRead(SchemaBase):
    node_id: str
    node_type: str
    entity_id: str | None = None
    label: str
    title: str
    subtitle: str | None = None
    status: str
    score: int | None = None
    group: str | None = None
    metadata: dict


class EvidenceMapEdgeRead(SchemaBase):
    edge_id: str
    source_node_id: str
    target_node_id: str
    edge_type: str
    status: str
    label: str
    score: int | None = None
    metadata: dict


class EvidenceMapSummaryRead(SchemaBase):
    section_count: int
    claim_count: int
    evidence_count: int
    source_count: int
    gap_count: int
    node_count: int
    edge_count: int
    direct_support_count: int
    weak_support_count: int
    missing_evidence_count: int
    source_unavailable_count: int
    untraced_edge_count: int
    citation_coverage_percent: int
    direct_support_percent: int


class EvidenceMapRead(SchemaBase):
    task_id: UUID
    draft_id: UUID
    draft_version: int
    report_template: str | None = None
    template_name: str | None = None
    nodes: list[EvidenceMapNodeRead]
    edges: list[EvidenceMapEdgeRead]
    summary: EvidenceMapSummaryRead
