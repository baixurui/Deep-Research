from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.schemas.knowledge_graph import (
    KnowledgeGraphEdgeRead,
    KnowledgeGraphNodeRead,
    KnowledgeGraphRead,
    KnowledgeGraphRebuildRequest,
    KnowledgeGraphRebuildResult,
    KnowledgeGraphSummaryRead,
    KnowledgeGraphTripleRead,
)
from app.services.knowledge_graph_service import (
    KnowledgeGraphEdge,
    KnowledgeGraphError,
    KnowledgeGraphNode,
    KnowledgeGraphResult,
    KnowledgeGraphService,
    KnowledgeGraphTriple,
)

router = APIRouter()


@router.get("/research-tasks/{task_id}/knowledge-graph/latest", response_model=KnowledgeGraphRead)
def get_latest_knowledge_graph(task_id: UUID, db: Session = Depends(get_db)) -> KnowledgeGraphRead:
    result = run_knowledge_graph(lambda: KnowledgeGraphService(db).get_latest_graph(task_id))
    return serialize_knowledge_graph(result)


@router.get("/research-tasks/{task_id}/drafts/{draft_id}/knowledge-graph", response_model=KnowledgeGraphRead)
def get_draft_knowledge_graph(task_id: UUID, draft_id: UUID, db: Session = Depends(get_db)) -> KnowledgeGraphRead:
    result = run_knowledge_graph(lambda: KnowledgeGraphService(db).get_graph(task_id, draft_id))
    return serialize_knowledge_graph(result)


@router.post("/research-tasks/{task_id}/drafts/{draft_id}/knowledge-graph/rebuild", response_model=KnowledgeGraphRebuildResult, status_code=201)
def rebuild_draft_knowledge_graph(
    task_id: UUID,
    draft_id: UUID,
    payload: KnowledgeGraphRebuildRequest,
    db: Session = Depends(get_db),
) -> KnowledgeGraphRebuildResult:
    result = run_knowledge_graph(
        lambda: KnowledgeGraphService(db).rebuild_graph(task_id, draft_id, force=payload.force, created_by=payload.created_by)
    )
    return KnowledgeGraphRebuildResult(created=result.created, graph=serialize_knowledge_graph(result.graph))


def run_knowledge_graph(action):
    try:
        return action()
    except KnowledgeGraphError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def serialize_knowledge_graph(result: KnowledgeGraphResult) -> KnowledgeGraphRead:
    return KnowledgeGraphRead(
        task_id=result.task_id,
        draft_id=result.draft_id,
        graph_id=result.graph_id,
        draft_version=result.draft_version,
        report_template=result.report_template,
        template_name=result.template_name,
        graph_version=result.graph_version,
        graph_fingerprint=result.graph_fingerprint,
        generated_at=result.generated_at,
        enrichment_mode=result.enrichment_mode,
        warnings=list(result.warnings),
        snapshot_artifact_id=result.snapshot_artifact_id,
        snapshot_path=result.snapshot_path,
        snapshot_svg_path=result.snapshot_svg_path,
        nodes=[serialize_node(node) for node in result.nodes],
        edges=[serialize_edge(edge) for edge in result.edges],
        triples=[serialize_triple(triple) for triple in result.triples],
        summary=KnowledgeGraphSummaryRead.model_validate(result.summary),
    )


def serialize_node(node: KnowledgeGraphNode) -> KnowledgeGraphNodeRead:
    return KnowledgeGraphNodeRead(
        node_id=node.node_id,
        node_type=node.node_type,
        entity_id=node.entity_id,
        label=node.label,
        title=node.title,
        subtitle=node.subtitle,
        status=node.status,
        score=node.score,
        group=node.group,
        aliases=list(node.aliases),
        provenance=[dict(item) for item in node.provenance],
        metadata=node.metadata,
    )


def serialize_edge(edge: KnowledgeGraphEdge) -> KnowledgeGraphEdgeRead:
    return KnowledgeGraphEdgeRead(
        edge_id=edge.edge_id,
        source_node_id=edge.source_node_id,
        target_node_id=edge.target_node_id,
        edge_type=edge.edge_type,
        status=edge.status,
        label=edge.label,
        score=edge.score,
        metadata=edge.metadata,
    )


def serialize_triple(triple: KnowledgeGraphTriple) -> KnowledgeGraphTripleRead:
    return KnowledgeGraphTripleRead(
        triple_id=triple.triple_id,
        subject_node_id=triple.subject_node_id,
        subject_label=triple.subject_label,
        subject_type=triple.subject_type,
        predicate=triple.predicate,
        predicate_label=triple.predicate_label,
        object_node_id=triple.object_node_id,
        object_label=triple.object_label,
        object_type=triple.object_type,
        status=triple.status,
        score=triple.score,
        evidence_ids=list(triple.evidence_ids),
        source_ids=list(triple.source_ids),
        provenance=[dict(item) for item in triple.provenance],
        metadata=triple.metadata,
    )
