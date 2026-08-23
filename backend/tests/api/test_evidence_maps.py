from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db
from app.main import app
from tests.api.test_citation_traces import create_task_workspace_and_draft, get_test_db

client = TestClient(app)


def test_evidence_map_projects_draft_structure_before_citation_trace(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, evidence = create_task_workspace_and_draft(session)

    response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/evidence-map")

    assert response.status_code == 200
    body = response.json()
    assert body["task_id"] == str(task.task_id)
    assert body["draft_id"] == str(draft.draft_id)
    assert body["summary"]["section_count"] == 1
    assert body["summary"]["claim_count"] == 4
    assert body["summary"]["evidence_count"] == 3
    assert body["summary"]["source_count"] == 2
    assert body["summary"]["gap_count"] == 1
    assert body["summary"]["untraced_edge_count"] == 3
    assert body["summary"]["citation_coverage_percent"] == 0

    node_ids = {node["node_id"] for node in body["nodes"]}
    assert "section:summary" in node_ids
    assert "claim:summary-C1" in node_ids
    assert f"evidence:{evidence['direct'].evidence_id}" in node_ids
    assert "gap:summary-C4:missing_evidence" in node_ids

    untraced_edges = [edge for edge in body["edges"] if edge["status"] == "untraced"]
    assert len(untraced_edges) == 3
    app.dependency_overrides.clear()


def test_evidence_map_uses_citation_trace_support_statuses(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, evidence = create_task_workspace_and_draft(session)
    trace_response = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/citations/trace", json={})
    assert trace_response.status_code == 201

    response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/evidence-map")

    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["direct_support_count"] == 1
    assert body["summary"]["weak_support_count"] == 1
    assert body["summary"]["missing_evidence_count"] == 1
    assert body["summary"]["source_unavailable_count"] == 1
    assert body["summary"]["untraced_edge_count"] == 0
    assert body["summary"]["citation_coverage_percent"] == 75
    assert body["summary"]["direct_support_percent"] == 25

    edge_by_target = {edge["target_node_id"]: edge for edge in body["edges"] if edge["edge_type"] == "claim_evidence"}
    direct_edge = edge_by_target[f"evidence:{evidence['direct'].evidence_id}"]
    weak_edge = edge_by_target[f"evidence:{evidence['weak'].evidence_id}"]
    unavailable_edge = edge_by_target[f"evidence:{evidence['unavailable'].evidence_id}"]
    assert direct_edge["status"] == "direct_support"
    assert direct_edge["score"] > weak_edge["score"]
    assert weak_edge["status"] == "weak_support"
    assert unavailable_edge["status"] == "source_unavailable"
    assert direct_edge["metadata"]["citation_label"]
    assert direct_edge["metadata"]["quote_excerpt"]

    claim_nodes = {node["entity_id"]: node for node in body["nodes"] if node["node_type"] == "claim"}
    assert claim_nodes["summary-C1"]["status"] == "direct_support"
    assert claim_nodes["summary-C2"]["status"] == "weak_support"
    assert claim_nodes["summary-C3"]["status"] == "source_unavailable"
    assert claim_nodes["summary-C4"]["status"] == "missing_evidence"
    app.dependency_overrides.clear()


def test_latest_evidence_map_returns_latest_draft_map(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, _ = create_task_workspace_and_draft(session)

    response = client.get(f"/api/v1/research-tasks/{task.task_id}/evidence-map/latest")

    assert response.status_code == 200
    assert response.json()["draft_id"] == str(draft.draft_id)
    app.dependency_overrides.clear()


def test_evidence_map_returns_404_for_missing_resources(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, _ = create_task_workspace_and_draft(session)
    missing_id = UUID("550e8400-e29b-41d4-a716-446655440000")

    missing_task = client.get(f"/api/v1/research-tasks/{missing_id}/drafts/{draft.draft_id}/evidence-map")
    missing_draft = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/{missing_id}/evidence-map")

    assert missing_task.status_code == 404
    assert missing_task.json()["detail"] == "未找到研究任务。"
    assert missing_draft.status_code == 404
    assert missing_draft.json()["detail"] == "报告初稿不存在。"
    app.dependency_overrides.clear()
