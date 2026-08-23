from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.schemas.evidence_map import EvidenceMapEdgeRead, EvidenceMapNodeRead, EvidenceMapRead, EvidenceMapSummaryRead
from app.services.evidence_map_service import EvidenceMapEdge, EvidenceMapError, EvidenceMapNode, EvidenceMapResult, EvidenceMapService

router = APIRouter()


@router.get("/research-tasks/{task_id}/evidence-map/latest", response_model=EvidenceMapRead)
def get_latest_evidence_map(task_id: UUID, db: Session = Depends(get_db)) -> EvidenceMapRead:
    result = run_evidence_map(lambda: EvidenceMapService(db).get_latest_map(task_id))
    return serialize_evidence_map(result)


@router.get("/research-tasks/{task_id}/drafts/{draft_id}/evidence-map", response_model=EvidenceMapRead)
def get_draft_evidence_map(task_id: UUID, draft_id: UUID, db: Session = Depends(get_db)) -> EvidenceMapRead:
    result = run_evidence_map(lambda: EvidenceMapService(db).get_map(task_id, draft_id))
    return serialize_evidence_map(result)


def run_evidence_map(action):
    try:
        return action()
    except EvidenceMapError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def serialize_evidence_map(result: EvidenceMapResult) -> EvidenceMapRead:
    return EvidenceMapRead(
        task_id=result.task_id,
        draft_id=result.draft_id,
        draft_version=result.draft_version,
        report_template=result.report_template,
        template_name=result.template_name,
        nodes=[serialize_node(node) for node in result.nodes],
        edges=[serialize_edge(edge) for edge in result.edges],
        summary=EvidenceMapSummaryRead.model_validate(result.summary),
    )


def serialize_node(node: EvidenceMapNode) -> EvidenceMapNodeRead:
    return EvidenceMapNodeRead(
        node_id=node.node_id,
        node_type=node.node_type,
        entity_id=node.entity_id,
        label=node.label,
        title=node.title,
        subtitle=node.subtitle,
        status=node.status,
        score=node.score,
        group=node.group,
        metadata=node.metadata,
    )


def serialize_edge(edge: EvidenceMapEdge) -> EvidenceMapEdgeRead:
    return EvidenceMapEdgeRead(
        edge_id=edge.edge_id,
        source_node_id=edge.source_node_id,
        target_node_id=edge.target_node_id,
        edge_type=edge.edge_type,
        status=edge.status,
        label=edge.label,
        score=edge.score,
        metadata=edge.metadata,
    )
