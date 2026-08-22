from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.enums import PlanStatus, ReportDraftStatus, SourceStatus, TaskStatus, WorkspaceInitStatus, WorkspacePoolStatus
from app.models.evidence import Evidence
from app.models.operation_log import OperationLog
from app.models.report_draft import ReportDraft
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.review_record import ReviewRecord
from app.models.shared_workspace import SharedWorkspace
from app.models.source import Source
from app.models.workspace_artifact import WorkspaceArtifact
from tests.api.test_citation_traces import create_task_workspace_and_draft, get_test_db

client = TestClient(app)


def create_passing_task_workspace_and_draft(session) -> tuple[ResearchTask, ReportDraft]:
    task = ResearchTask(
        industry_name="充电基础设施",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业进入机会",
        target_audience="战略团队",
        exclusion_scope="不包含投资建议",
        created_by="user-1",
        status=TaskStatus.INGESTING,
    )
    workspace = SharedWorkspace(
        task=task,
        init_status=WorkspaceInitStatus.READY,
        source_pool_status=WorkspacePoolStatus.ACTIVE,
        evidence_pool_status=WorkspacePoolStatus.ACTIVE,
        draft_pool_status=WorkspacePoolStatus.ACTIVE,
        pool_statuses={
            "source": WorkspacePoolStatus.ACTIVE.value,
            "evidence": WorkspacePoolStatus.ACTIVE.value,
            "draft": WorkspacePoolStatus.ACTIVE.value,
            "chart": WorkspacePoolStatus.EMPTY.value,
            "review": WorkspacePoolStatus.EMPTY.value,
        },
    )
    ResearchPlan(task=task, status=PlanStatus.CONFIRMED)
    source = Source(
        workspace=workspace,
        task=task,
        source_type="file",
        source_name="充电基础设施白皮书",
        publisher="用户资料库",
        license_status="user_uploaded",
        access_method="upload",
        tier="tier_1",
        status=SourceStatus.READY,
        source_metadata={"parsed_path": "storage/sources/smoke/parsed.md"},
        created_by="user-1",
    )
    session.add_all([task, workspace, source])
    session.flush()

    market = Evidence(
        workspace=workspace,
        task=task,
        source=source,
        evidence_type="metric",
        subject="市场规模",
        evidence_text="2024 年中国充电基础设施市场规模达到 1200 亿元。",
        quote="2024 年中国充电基础设施市场规模达到 1200 亿元。",
        metric_name="市场规模",
        value_text="1200 亿元",
        numeric_value=1200,
        unit="亿元",
        region="中国",
        time_range="2024",
        source_location="第 1 行",
        confidence_score=92,
        status="approved",
        fingerprint="quality-pass-market",
        created_by="user-1",
    )
    growth = Evidence(
        workspace=workspace,
        task=task,
        source=source,
        evidence_type="metric",
        subject="增长趋势",
        evidence_text="2025 年公共充电桩数量同比增长 35%。",
        quote="2025 年公共充电桩数量同比增长 35%。",
        metric_name="同比增长",
        value_text="35%",
        numeric_value=35,
        unit="%",
        region="中国",
        time_range="2025",
        source_location="第 2 行",
        confidence_score=90,
        status="approved",
        fingerprint="quality-pass-growth",
        created_by="user-1",
    )
    session.add_all([market, growth])
    session.flush()

    draft = ReportDraft(
        workspace=workspace,
        task=task,
        version=1,
        title="充电基础设施行业进入研究报告初稿",
        status=ReportDraftStatus.READY,
        markdown="# 初稿",
        sections=[
            {
                "section_id": "summary",
                "title": "摘要与关键结论",
                "status": "ready",
                "summary": "摘要",
                "evidence_ids": [str(market.evidence_id), str(growth.evidence_id)],
                "claims": [
                    {
                        "claim_id": "summary-C1",
                        "claim_type": "fact",
                        "claim_text": "市场规模方面，市场规模为 1200 亿元。 [E1]",
                        "confidence": 92,
                        "status": "supported",
                        "evidence_ids": [str(market.evidence_id)],
                    },
                    {
                        "claim_id": "summary-C2",
                        "claim_type": "fact",
                        "claim_text": "增长趋势方面，2025 年同比增长 35%。 [E2]",
                        "confidence": 90,
                        "status": "supported",
                        "evidence_ids": [str(growth.evidence_id)],
                    },
                ],
                "missing_evidence_note": None,
            }
        ],
        evidence_ids=[str(market.evidence_id), str(growth.evidence_id)],
        chart_suggestions=[],
        coverage={"coverage_percent": 100},
        draft_metadata={"evidence_fingerprint": "quality-pass-fingerprint"},
        created_by="writer-1",
    )
    session.add(draft)
    session.commit()
    return task, draft


def test_quality_review_blocks_draft_with_missing_or_unavailable_citations_and_updates_workspace(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, _ = create_task_workspace_and_draft(session)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run",
        json={"created_by": "critic-1"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["created"] is True
    review = body["review"]
    assert review["status"] == "blocked"
    assert review["score"] < 75
    assert review["citation_coverage_percent"] == 75
    assert review["direct_support_percent"] == 25
    assert review["weak_support_percent"] == 25
    assert review["claim_count"] == 4
    assert review["citation_count"] == 4
    assert review["blocker_count"] == 3
    assert any(check["check_id"] == "missing_evidence" and check["status"] == "failed" for check in review["checks"])
    assert any(finding["support_status"] == "missing_evidence" for finding in review["findings"])
    assert any(finding["support_status"] == "source_unavailable" for finding in review["findings"])
    assert review["metadata"]["generator_version"] == "rule_based_quality_gate_v1"

    stored = session.scalars(select(ReviewRecord).where(ReviewRecord.task_id == task.task_id)).one()
    assert str(stored.review_id) == review["review_id"]

    artifact = session.scalars(
        select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "quality_review_snapshot")
    ).one()
    assert artifact.artifact_metadata["review_id"] == review["review_id"]
    assert artifact.artifact_metadata["review_status"] == "blocked"

    log = session.scalars(select(OperationLog).where(OperationLog.task_id == task.task_id, OperationLog.action == "quality_review_completed")).one()
    assert log.details["review_id"] == review["review_id"]
    assert log.details["review_status"] == "blocked"

    session.refresh(task.workspace)
    assert task.workspace.review_record_status == WorkspacePoolStatus.BLOCKED
    assert task.workspace.pool_statuses["review"] == "blocked"
    app.dependency_overrides.clear()


def test_quality_review_passes_clean_draft_and_marks_review_pool_ready(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft = create_passing_task_workspace_and_draft(session)

    response = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run", json={"created_by": "critic-1"})

    assert response.status_code == 201
    review = response.json()["review"]
    assert review["status"] == "passed"
    assert review["score"] >= 90
    assert review["citation_coverage_percent"] == 100
    assert review["direct_support_percent"] == 100
    assert review["blocker_count"] == 0
    assert review["warning_count"] == 0
    assert review["required_actions"] == []

    session.refresh(task.workspace)
    assert task.workspace.review_record_status == WorkspacePoolStatus.READY
    assert task.workspace.pool_statuses["review"] == "ready"
    app.dependency_overrides.clear()


def test_quality_review_generation_is_idempotent_until_forced(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft = create_passing_task_workspace_and_draft(session)

    first = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run", json={})
    second = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run", json={})
    forced = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run", json={"force": True})

    assert first.status_code == 201
    assert second.status_code == 201
    assert forced.status_code == 201
    assert first.json()["created"] is True
    assert second.json()["created"] is False
    assert forced.json()["created"] is True
    assert first.json()["review"]["review_id"] == second.json()["review"]["review_id"]
    assert first.json()["review"]["review_id"] != forced.json()["review"]["review_id"]
    assert len(session.scalars(select(ReviewRecord).where(ReviewRecord.draft_id == draft.draft_id)).all()) == 2
    app.dependency_overrides.clear()


def test_list_and_latest_quality_reviews(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft = create_passing_task_workspace_and_draft(session)
    generated = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run", json={}).json()

    list_response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews")
    latest_response = client.get(f"/api/v1/research-tasks/{task.task_id}/quality-reviews/latest")

    assert list_response.status_code == 200
    assert latest_response.status_code == 200
    assert len(list_response.json()) == 1
    assert latest_response.json()["draft_id"] == str(draft.draft_id)
    assert latest_response.json()["review"]["review_id"] == generated["review"]["review_id"]
    app.dependency_overrides.clear()


def test_quality_review_can_require_existing_citation_traces(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft = create_passing_task_workspace_and_draft(session)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run",
        json={"auto_trace": False},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "暂无引用溯源，请先生成后再运行质量门禁。"
    app.dependency_overrides.clear()


def test_quality_review_endpoints_return_404_for_missing_resources(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft = create_passing_task_workspace_and_draft(session)
    missing_id = UUID("550e8400-e29b-41d4-a716-446655440000")

    missing_task_response = client.get(f"/api/v1/research-tasks/{missing_id}/drafts/{draft.draft_id}/quality-reviews")
    missing_draft_response = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{missing_id}/quality-reviews/run", json={})

    assert missing_task_response.status_code == 404
    assert missing_task_response.json()["detail"] == "未找到研究任务。"
    assert missing_draft_response.status_code == 404
    assert missing_draft_response.json()["detail"] == "报告初稿不存在。"
    app.dependency_overrides.clear()
