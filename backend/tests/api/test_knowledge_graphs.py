from __future__ import annotations

from pathlib import Path
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.knowledge_graph import KnowledgeGraph, KnowledgeGraphEdgeRecord, KnowledgeGraphNodeRecord
from app.models.operation_log import OperationLog
from app.models.research_task import ResearchTask
from app.models.workspace_artifact import WorkspaceArtifact
from app.models.enums import TaskStatus
from tests.api.test_citation_traces import create_task_workspace_and_draft, get_test_db

client = TestClient(app)


def test_latest_knowledge_graph_projects_draft_structure_and_entities(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, _ = create_task_workspace_and_draft(session)

    response = client.get(f"/api/v1/research-tasks/{task.task_id}/knowledge-graph/latest")

    assert response.status_code == 200
    body = response.json()
    assert body["task_id"] == str(task.task_id)
    assert body["draft_id"] == str(draft.draft_id)
    assert body["graph_version"] == "knowledge_graph_triples_v1"
    assert body["snapshot_artifact_id"] is None
    assert body["summary"]["section_count"] == 1
    assert body["summary"]["claim_count"] == 4
    assert body["summary"]["evidence_count"] == 3
    assert body["summary"]["source_count"] == 2
    assert body["summary"]["gap_count"] == 1
    assert body["summary"]["context_count"] >= 6
    assert body["summary"]["chart_count"] == 0
    assert body["summary"]["node_count"] > 10
    assert body["summary"]["entity_count"] > 0
    assert body["summary"]["triple_count"] == body["summary"]["relation_count"]
    assert len(body["triples"]) == body["summary"]["triple_count"]

    node_types = {node["node_type"] for node in body["nodes"]}
    assert {"task", "draft", "section", "claim", "evidence", "source", "gap"}.issubset(node_types)
    assert any(node["node_type"] in {"entity", "company", "organization", "policy", "product", "indicator", "event", "concept"} for node in body["nodes"])
    assert any(edge["edge_type"] == "task_draft" for edge in body["edges"])
    assert any(edge["edge_type"].endswith("_entity") for edge in body["edges"])
    assert any(triple["predicate"] == "task_draft" for triple in body["triples"])
    assert any(triple["predicate"].endswith("_entity") for triple in body["triples"])
    task_draft_triple = next(triple for triple in body["triples"] if triple["predicate"] == "task_draft")
    assert task_draft_triple["subject_type"] == "task"
    assert task_draft_triple["object_type"] == "draft"
    assert task_draft_triple["subject_label"] == task.industry_name
    assert task_draft_triple["object_label"] == draft.title
    app.dependency_overrides.clear()


def test_rebuild_knowledge_graph_creates_snapshot_artifact_and_is_idempotent_until_forced(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, _ = create_task_workspace_and_draft(session)
    snapshot_paths: list[Path] = []

    try:
        first_response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/knowledge-graph/rebuild",
            json={"created_by": "graph-user"},
        )
        assert first_response.status_code == 201
        first_body = first_response.json()
        assert first_body["created"] is True
        first_graph = first_body["graph"]

        artifact = session.scalars(
            select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "knowledge_graph_snapshot")
        ).one()
        assert artifact.artifact_metadata["draft_id"] == str(draft.draft_id)
        assert artifact.artifact_metadata["graph_fingerprint"] == first_graph["graph_fingerprint"]
        assert Path(artifact.artifact_metadata["snapshot_path"]).exists()
        assert Path(artifact.artifact_metadata["snapshot_svg_path"]).exists()
        assert artifact.artifact_metadata["triple_count"] == first_graph["summary"]["triple_count"]
        snapshot_paths.extend([Path(artifact.artifact_metadata["snapshot_path"]), Path(artifact.artifact_metadata["snapshot_svg_path"])])
        snapshot = Path(artifact.artifact_metadata["snapshot_path"]).read_text(encoding="utf-8")
        assert '"triples"' in snapshot

        persisted_graph = session.scalars(select(KnowledgeGraph).where(KnowledgeGraph.task_id == task.task_id)).one()
        assert str(persisted_graph.graph_id) == first_graph["graph_id"]
        assert persisted_graph.snapshot_artifact_id == artifact.artifact_id
        assert len(session.scalars(select(KnowledgeGraphNodeRecord).where(KnowledgeGraphNodeRecord.graph_id == persisted_graph.graph_id)).all()) == first_graph["summary"]["node_count"]
        assert len(session.scalars(select(KnowledgeGraphEdgeRecord).where(KnowledgeGraphEdgeRecord.graph_id == persisted_graph.graph_id)).all()) == first_graph["summary"]["edge_count"]

        log = session.scalars(select(OperationLog).where(OperationLog.task_id == task.task_id, OperationLog.action == "knowledge_graph_rebuilt")).one()
        assert log.details["artifact_id"] == str(artifact.artifact_id)

        session.delete(persisted_graph)
        session.commit()

        second_response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/knowledge-graph/rebuild",
            json={"created_by": "graph-user"},
        )
        assert second_response.status_code == 201
        assert second_response.json()["created"] is False
        assert second_response.json()["graph"]["graph_id"] is not None
        assert session.scalars(select(KnowledgeGraph).where(KnowledgeGraph.task_id == task.task_id)).one()
        assert len(session.scalars(select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "knowledge_graph_snapshot")).all()) == 1

        forced_response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/knowledge-graph/rebuild",
            json={"force": True, "created_by": "graph-user"},
        )
        assert forced_response.status_code == 201
        assert forced_response.json()["created"] is True
        assert len(session.scalars(select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "knowledge_graph_snapshot")).all()) == 2

        for artifact_item in session.scalars(
            select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "knowledge_graph_snapshot")
        ).all():
            snapshot_path = Path(str(artifact_item.artifact_metadata["snapshot_path"]))
            snapshot_svg_path = Path(str(artifact_item.artifact_metadata["snapshot_svg_path"]))
            if snapshot_path.exists():
                snapshot_path.unlink()
            if snapshot_svg_path.exists():
                snapshot_svg_path.unlink()
    finally:
        app.dependency_overrides.clear()


def test_knowledge_graph_endpoints_return_404_for_missing_resources(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, _ = create_task_workspace_and_draft(session)
    missing_id = UUID("550e8400-e29b-41d4-a716-446655440000")

    missing_task = client.get(f"/api/v1/research-tasks/{missing_id}/knowledge-graph/latest")
    missing_draft = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/{missing_id}/knowledge-graph")

    assert missing_task.status_code == 404
    assert missing_task.json()["detail"] == "Research task not found"
    assert missing_draft.status_code == 404
    assert missing_draft.json()["detail"] == "知识图谱初稿不存在。"
    app.dependency_overrides.clear()


def test_latest_knowledge_graph_requires_a_report_draft(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = ResearchTask(
        industry_name="新能源",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业进入机会",
        target_audience="战略团队",
        exclusion_scope="不包含投资建议",
        created_by="user-1",
        status=TaskStatus.INGESTING,
    )
    session.add(task)
    session.commit()

    response = client.get(f"/api/v1/research-tasks/{task.task_id}/knowledge-graph/latest")

    assert response.status_code == 404
    assert response.json()["detail"] == "暂无报告初稿，请先生成报告初稿。"
    app.dependency_overrides.clear()

