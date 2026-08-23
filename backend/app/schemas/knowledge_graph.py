from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import SchemaBase


class KnowledgeGraphNodeRead(SchemaBase):
    node_id: str
    node_type: str
    entity_id: str | None = None
    label: str
    title: str
    subtitle: str | None = None
    status: str
    score: int | None = None
    group: str | None = None
    aliases: list[str] = Field(default_factory=list)
    provenance: list[dict] = Field(default_factory=list)
    metadata: dict


class KnowledgeGraphEdgeRead(SchemaBase):
    edge_id: str
    source_node_id: str
    target_node_id: str
    edge_type: str
    status: str
    label: str
    score: int | None = None
    metadata: dict


class KnowledgeGraphTripleRead(SchemaBase):
    triple_id: str
    subject_node_id: str
    subject_label: str
    subject_type: str
    predicate: str
    predicate_label: str
    object_node_id: str
    object_label: str
    object_type: str
    status: str
    score: int | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    provenance: list[dict] = Field(default_factory=list)
    metadata: dict


class KnowledgeGraphSummaryRead(SchemaBase):
    section_count: int
    claim_count: int
    evidence_count: int
    source_count: int
    gap_count: int
    context_count: int
    chart_count: int
    entity_count: int
    concept_count: int
    indicator_count: int
    company_count: int
    policy_count: int
    product_count: int
    event_count: int
    node_count: int
    edge_count: int
    triple_count: int
    relation_count: int
    direct_support_count: int
    weak_support_count: int
    missing_evidence_count: int
    source_unavailable_count: int
    untraced_edge_count: int
    citation_coverage_percent: int
    direct_support_percent: int
    entity_mention_count: int
    chart_link_count: int
    node_type_counts: dict[str, int] = Field(default_factory=dict)
    relation_type_counts: dict[str, int] = Field(default_factory=dict)


class KnowledgeGraphRead(SchemaBase):
    task_id: UUID
    draft_id: UUID
    graph_id: UUID | None = None
    draft_version: int
    report_template: str | None = None
    template_name: str | None = None
    graph_version: str
    graph_fingerprint: str
    generated_at: datetime
    enrichment_mode: str
    warnings: list[str] = Field(default_factory=list)
    snapshot_artifact_id: UUID | None = None
    snapshot_path: str | None = None
    snapshot_svg_path: str | None = None
    nodes: list[KnowledgeGraphNodeRead]
    edges: list[KnowledgeGraphEdgeRead]
    triples: list[KnowledgeGraphTripleRead]
    summary: KnowledgeGraphSummaryRead


class KnowledgeGraphRebuildRequest(SchemaBase):
    force: bool = False
    created_by: str = Field(default="local-user", min_length=1, max_length=255)


class KnowledgeGraphRebuildResult(SchemaBase):
    created: bool
    graph: KnowledgeGraphRead
