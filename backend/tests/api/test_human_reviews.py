from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.human_review import HumanReview
from app.models.operation_log import OperationLog
from app.models.report_draft import ReportDraft
from app.models.workspace_artifact import WorkspaceArtifact
from tests.api.test_citation_traces import create_task_workspace_and_draft, get_test_db

client = TestClient(app)


def test_human_review_applies_quality_findings_to_new_draft_version(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, source_draft, _ = create_task_workspace_and_draft(session)
    quality_response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{source_draft.draft_id}/quality-reviews/run",
        json={"created_by": "critic-1"},
    )
    quality_review = quality_response.json()["review"]

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{source_draft.draft_id}/human-reviews/apply",
        json={
            "reviewer_id": "reviewer-1",
            "section_id": "summary",
            "instruction": "删除无证据和来源不可复查的断言，保留可复核证据并降低弱证据确定性。",
            "quality_review_id": quality_review["review_id"],
            "created_by": "reviewer-1",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["created"] is True
    assert body["source_draft_id"] == str(source_draft.draft_id)
    assert body["result_draft_id"] != str(source_draft.draft_id)
    assert body["draft"]["version"] == 2
    assert body["draft"]["metadata"]["source_draft_id"] == str(source_draft.draft_id)
    assert body["draft"]["metadata"]["quality_review_id"] == quality_review["review_id"]
    assert body["revision"]["quality_review_id"] == quality_review["review_id"]
    assert body["revision"]["revision_mode"] == "section_rerun"
    assert body["revision"]["status"] == "applied"
    assert body["revision"]["required_actions_snapshot"] == quality_review["required_actions"]
    assert "删除 2 条阻断断言" in body["revision"]["change_summary"]
    assert "summary-C3" in body["revision"]["metadata"]["revision_notes"]["dropped_claim_ids"]
    assert "summary-C4" in body["revision"]["metadata"]["revision_notes"]["dropped_claim_ids"]
    assert "summary-C2" in body["revision"]["metadata"]["revision_notes"]["downgraded_claim_ids"]

    session.refresh(source_draft)
    assert source_draft.version == 1
    assert len(source_draft.sections[0]["claims"]) == 4

    result_draft = session.get(ReportDraft, UUID(body["result_draft_id"]))
    assert result_draft is not None
    revised_section = result_draft.sections[0]
    assert revised_section["status"] == "ready"
    assert revised_section["missing_evidence_note"] is None
    assert [claim["claim_id"] for claim in revised_section["claims"]] == ["summary-C1", "summary-C2"]
    assert revised_section["claims"][1]["status"] == "needs_review"
    assert result_draft.coverage["coverage_percent"] == 100

    revision = session.scalars(select(HumanReview).where(HumanReview.task_id == task.task_id)).one()
    assert str(revision.result_draft_id) == body["result_draft_id"]

    report_artifacts = session.scalars(
        select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "report_draft_markdown")
    ).all()
    report_artifact = next(artifact for artifact in report_artifacts if artifact.artifact_metadata["draft_id"] == body["result_draft_id"])
    revision_artifact = session.scalars(
        select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "human_review_revision")
    ).one()
    assert revision_artifact.artifact_metadata["revision_id"] == str(revision.revision_id)
    assert revision_artifact.artifact_metadata["report_artifact_id"] == str(report_artifact.artifact_id)

    log = session.scalars(select(OperationLog).where(OperationLog.task_id == task.task_id, OperationLog.action == "human_review_revision_applied")).one()
    assert log.details["revision_id"] == str(revision.revision_id)
    assert log.details["result_draft_id"] == body["result_draft_id"]
    assert task.workspace.pool_statuses["review"] == "active"
    app.dependency_overrides.clear()


def test_human_review_accepts_manual_replacement_claims(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, source_draft, evidence = create_task_workspace_and_draft(session)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{source_draft.draft_id}/human-reviews/apply",
        json={
            "reviewer_id": "reviewer-1",
            "revision_mode": "manual_edit",
            "section_id": "summary",
            "instruction": "改为只陈述已核验的市场规模事实。",
            "replacement_summary": "本节仅保留已核验的市场规模事实，竞争与政策判断待后续补证。",
            "replacement_claims": [
                {
                    "claim_id": "summary-R1",
                    "claim_type": "fact",
                    "claim_text": "市场规模方面，市场规模为 1.2 万亿元。 [E1]",
                    "confidence": 88,
                    "status": "supported",
                    "evidence_ids": [str(evidence["direct"].evidence_id)],
                }
            ],
            "created_by": "reviewer-1",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["revision"]["revision_mode"] == "manual_edit"
    assert body["draft"]["sections"][0]["summary"] == "本节仅保留已核验的市场规模事实，竞争与政策判断待后续补证。"
    assert body["draft"]["sections"][0]["claims"][0]["claim_id"] == "summary-R1"
    app.dependency_overrides.clear()


def test_list_and_latest_human_reviews(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, source_draft, _ = create_task_workspace_and_draft(session)
    generated = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{source_draft.draft_id}/human-reviews/apply",
        json={"section_id": "summary", "instruction": "先删除无证据断言。"},
    ).json()

    list_response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/{source_draft.draft_id}/human-reviews")
    latest_response = client.get(f"/api/v1/research-tasks/{task.task_id}/human-reviews/latest")

    assert list_response.status_code == 200
    assert latest_response.status_code == 200
    assert len(list_response.json()) == 1
    assert list_response.json()[0]["revision_id"] == generated["revision"]["revision_id"]
    assert latest_response.json()["revision"]["revision_id"] == generated["revision"]["revision_id"]
    assert latest_response.json()["draft"]["draft_id"] == generated["draft"]["draft_id"]
    app.dependency_overrides.clear()


def test_human_review_endpoints_return_chinese_errors(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, source_draft, _ = create_task_workspace_and_draft(session)
    missing_id = UUID("550e8400-e29b-41d4-a716-446655440000")

    missing_task_response = client.get(f"/api/v1/research-tasks/{missing_id}/drafts/{source_draft.draft_id}/human-reviews")
    missing_draft_response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{missing_id}/human-reviews/apply",
        json={"section_id": "summary", "instruction": "修订。"},
    )
    missing_section_response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{source_draft.draft_id}/human-reviews/apply",
        json={"section_id": "not-exists", "instruction": "修订。"},
    )

    assert missing_task_response.status_code == 404
    assert missing_task_response.json()["detail"] == "未找到研究任务。"
    assert missing_draft_response.status_code == 404
    assert missing_draft_response.json()["detail"] == "报告初稿不存在。"
    assert missing_section_response.status_code == 404
    assert missing_section_response.json()["detail"] == "报告章节不存在。"
    app.dependency_overrides.clear()
