from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.citation_trace import CitationTrace
from app.models.enums import PlanStatus, ReportDraftStatus, SourceStatus, TaskStatus, WorkspaceInitStatus, WorkspacePoolStatus
from app.models.evidence import Evidence
from app.models.operation_log import OperationLog
from app.models.report_draft import ReportDraft
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.source import Source
from app.models.workspace_artifact import WorkspaceArtifact
from app.services.citation_trace_service import evidence_directly_overlaps_claim

client = TestClient(app)


def test_evidence_overlap_accepts_exact_non_numeric_text_match():
    claim_text = "\u5934\u90e8\u4f01\u4e1a\u6301\u7eed\u964d\u4ef7\u53ef\u80fd\u538b\u7f29\u4e8c\u4e09\u7ebf\u4f01\u4e1a\u5229\u6da6"
    evidence = Evidence(
        subject="\u7ade\u4e89\u683c\u5c40",
        evidence_text=claim_text,
        quote=claim_text,
    )

    assert evidence_directly_overlaps_claim(claim_text, evidence) is True


def get_test_db(session):
    def _get_db():
        yield session

    return _get_db


def create_task_workspace_and_draft(session) -> tuple[ResearchTask, ReportDraft, dict[str, Evidence]]:
    task = ResearchTask(
        industry_name="新能源汽车",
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
    ready_source = Source(
        workspace=workspace,
        task=task,
        source_type="file",
        source_name="行业白皮书",
        publisher="用户资料库",
        license_status="user_uploaded",
        access_method="upload",
        tier="tier_1",
        status=SourceStatus.READY,
        source_metadata={"parsed_path": "storage/sources/smoke/parsed.md"},
        created_by="user-1",
    )
    unavailable_source = Source(
        workspace=workspace,
        task=task,
        source_type="url",
        source_name="失效来源",
        source_url="https://example.com/report",
        publisher="示例机构",
        license_status="public",
        access_method="web_fetch",
        tier="tier_3",
        status=SourceStatus.FAILED,
        failure_reason="来源已失效",
        source_metadata={"raw_path": "storage/sources/smoke/raw.html"},
        created_by="user-1",
    )
    session.add_all([task, workspace, ready_source, unavailable_source])
    session.flush()

    direct = Evidence(
        workspace=workspace,
        task=task,
        source=ready_source,
        evidence_type="metric",
        subject="市场规模",
        evidence_text="2024 年中国新能源汽车市场规模达到 1.2 万亿元。",
        quote="2024 年中国新能源汽车市场规模达到 1.2 万亿元。",
        metric_name="市场规模",
        value_text="1.2 万亿元",
        numeric_value=1.2,
        unit="万亿元",
        region="中国",
        time_range="2024",
        source_location="第 1 行",
        confidence_score=88,
        status="extracted",
        fingerprint="citation-direct",
        created_by="user-1",
    )
    weak = Evidence(
        workspace=workspace,
        task=task,
        source=ready_source,
        evidence_type="metric",
        subject="竞争格局",
        evidence_text="头部企业 CR3 份额达到 62%。",
        quote="头部企业 CR3 份额达到 62%。",
        metric_name="CR3",
        value_text="62%",
        numeric_value=62,
        unit="%",
        region="中国",
        time_range="2024",
        source_location="第 2 行",
        confidence_score=55,
        status="needs_review",
        fingerprint="citation-weak",
        created_by="user-1",
    )
    unavailable = Evidence(
        workspace=workspace,
        task=task,
        source=unavailable_source,
        evidence_type="claim",
        subject="政策监管",
        evidence_text="政策继续强调充电基础设施与消费促进。",
        quote="政策继续强调充电基础设施与消费促进。",
        region="中国",
        time_range="2024",
        source_location="第 3 行",
        confidence_score=80,
        status="extracted",
        fingerprint="citation-unavailable",
        created_by="user-1",
    )
    session.add_all([direct, weak, unavailable])
    session.flush()

    draft = ReportDraft(
        workspace=workspace,
        task=task,
        version=1,
        title="新能源汽车行业进入研究报告初稿",
        status=ReportDraftStatus.NEEDS_EVIDENCE,
        markdown="# 初稿",
        sections=[
            {
                "section_id": "summary",
                "title": "摘要与关键结论",
                "status": "needs_evidence",
                "summary": "摘要",
                "evidence_ids": [str(direct.evidence_id), str(weak.evidence_id), str(unavailable.evidence_id)],
                "claims": [
                    {
                        "claim_id": "summary-C1",
                        "claim_type": "fact",
                        "claim_text": "市场规模方面，市场规模为 1.2 万亿元。 [E1]",
                        "confidence": 88,
                        "status": "supported",
                        "evidence_ids": [str(direct.evidence_id)],
                    },
                    {
                        "claim_id": "summary-C2",
                        "claim_type": "fact",
                        "claim_text": "竞争格局方面，CR3为 62%。 [E2]",
                        "confidence": 55,
                        "status": "supported",
                        "evidence_ids": [str(weak.evidence_id)],
                    },
                    {
                        "claim_id": "summary-C3",
                        "claim_type": "inference",
                        "claim_text": "政策继续强调充电基础设施与消费促进。 [E3]",
                        "confidence": 80,
                        "status": "supported",
                        "evidence_ids": [str(unavailable.evidence_id)],
                    },
                    {
                        "claim_id": "summary-C4",
                        "claim_type": "unknown",
                        "claim_text": "当前证据不足，本章节暂不输出确定性结论。",
                        "confidence": 0,
                        "status": "needs_evidence",
                        "evidence_ids": [],
                    },
                ],
                "missing_evidence_note": "需要补证。",
            }
        ],
        evidence_ids=[str(direct.evidence_id), str(weak.evidence_id), str(unavailable.evidence_id)],
        chart_suggestions=[],
        coverage={"coverage_percent": 75},
        draft_metadata={"evidence_fingerprint": "citation-fingerprint"},
        created_by="writer-1",
    )
    session.add(draft)
    session.commit()
    return task, draft, {"direct": direct, "weak": weak, "unavailable": unavailable}


def test_trace_report_draft_creates_claim_level_citation_records_artifact_and_log(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, evidence = create_task_workspace_and_draft(session)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/citations/trace",
        json={"created_by": "trace-user"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["created"] is True
    assert body["citation_count"] == 4
    assert body["claim_count"] == 4
    assert body["cited_claim_count"] == 3
    assert body["citation_coverage_percent"] == 75
    assert body["direct_support_count"] == 1
    assert body["weak_support_count"] == 1
    assert body["missing_evidence_count"] == 1
    assert body["source_unavailable_count"] == 1

    statuses = {trace["claim_id"]: trace["support_status"] for trace in body["traces"]}
    assert statuses["summary-C1"] == "direct_support"
    assert statuses["summary-C2"] == "weak_support"
    assert statuses["summary-C3"] == "source_unavailable"
    assert statuses["summary-C4"] == "missing_evidence"

    direct_trace = next(trace for trace in body["traces"] if trace["claim_id"] == "summary-C1")
    assert direct_trace["evidence_id"] == str(evidence["direct"].evidence_id)
    assert direct_trace["source_id"] == str(evidence["direct"].source_id)
    assert direct_trace["source_location"] == "第 1 行"
    assert direct_trace["quote_excerpt"] == "2024 年中国新能源汽车市场规模达到 1.2 万亿元。"
    assert direct_trace["source_snapshot"]["source_name"] == "行业白皮书"
    assert direct_trace["evidence_snapshot"]["subject"] == "市场规模"
    assert direct_trace["metadata"]["generator_version"] == "rule_based_citation_trace_v1"

    artifact = session.scalars(
        select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "citation_trace_snapshot")
    ).one()
    assert artifact.artifact_metadata["draft_id"] == str(draft.draft_id)
    assert artifact.artifact_metadata["trace_count"] == 4

    log = session.scalars(select(OperationLog).where(OperationLog.task_id == task.task_id, OperationLog.action == "citation_traces_generated")).one()
    assert log.details["citation_coverage_percent"] == 75
    assert log.details["artifact_id"] == str(artifact.artifact_id)
    app.dependency_overrides.clear()


def test_citation_trace_generation_is_idempotent_until_forced(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, _ = create_task_workspace_and_draft(session)

    first = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/citations/trace", json={})
    second = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/citations/trace", json={})
    forced = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/citations/trace", json={"force": True})

    assert first.status_code == 201
    assert second.status_code == 201
    assert forced.status_code == 201
    assert first.json()["created"] is True
    assert second.json()["created"] is False
    assert forced.json()["created"] is True
    assert len(session.scalars(select(CitationTrace).where(CitationTrace.draft_id == draft.draft_id)).all()) == 4
    app.dependency_overrides.clear()


def test_list_and_latest_citation_traces(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, _ = create_task_workspace_and_draft(session)
    generated = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/citations/trace", json={}).json()

    list_response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/citations")
    latest_response = client.get(f"/api/v1/research-tasks/{task.task_id}/citations/latest")

    assert list_response.status_code == 200
    assert latest_response.status_code == 200
    assert len(list_response.json()) == generated["citation_count"]
    assert latest_response.json()["draft_id"] == str(draft.draft_id)
    assert latest_response.json()["citation_count"] == generated["citation_count"]
    app.dependency_overrides.clear()


def test_citation_trace_endpoints_return_404_for_missing_resources(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task, draft, _ = create_task_workspace_and_draft(session)
    missing_id = UUID("550e8400-e29b-41d4-a716-446655440000")

    missing_task_response = client.get(f"/api/v1/research-tasks/{missing_id}/drafts/{draft.draft_id}/citations")
    missing_draft_response = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{missing_id}/citations/trace", json={})

    assert missing_task_response.status_code == 404
    assert missing_task_response.json()["detail"] == "未找到研究任务。"
    assert missing_draft_response.status_code == 404
    assert missing_draft_response.json()["detail"] == "报告初稿不存在。"
    app.dependency_overrides.clear()
