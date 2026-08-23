from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.agent_run import AgentRun
from app.models.citation_trace import CitationTrace
from app.models.enums import ConfirmationAction, ExportFormat, HumanReviewRevisionMode, HumanReviewStatus, PlanStatus, QualityReviewStatus, SourceDiscoveryCandidateStatus, SourceDiscoveryRunStatus, WorkspaceArtifactStatus
from app.models.evidence import Evidence
from app.models.export_record import ExportRecord
from app.models.human_review import HumanReview
from app.models.knowledge_graph import KnowledgeGraph, KnowledgeGraphEdgeRecord, KnowledgeGraphNodeRecord
from app.models.operation_log import OperationLog
from app.models.plan_confirmation import PlanConfirmation
from app.models.report_draft import ReportDraft
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.source_discovery import SourceDiscoveryCandidate, SourceDiscoveryRun
from app.models.review_record import ReviewRecord
from app.models.source import Source
from app.models.workspace_artifact import WorkspaceArtifact
from tests.api.test_citation_traces import create_task_workspace_and_draft

client = TestClient(app)


def get_test_db(session):
    def _get_db():
        yield session

    return _get_db


def test_create_research_task_returns_task_and_workspace(session):
    app.dependency_overrides[get_db] = get_test_db(session)

    payload = {
        "industry_name": "新能源",
        "region": "中国",
        "time_range": "2024-2025",
        "research_goal": "评估行业机会",
        "target_audience": "投资团队",
        "exclusion_scope": "不包含海外市场",
        "created_by": "user-1",
    }

    response = client.post("/api/v1/research-tasks", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert UUID(body["task_id"])
    assert UUID(body["workspace_id"])
    assert body["status"] == "planning"
    assert body["report_template"] == "industry_entry"

    app.dependency_overrides.clear()


def test_create_research_task_accepts_report_template(session):
    app.dependency_overrides[get_db] = get_test_db(session)

    payload = {
        "industry_name": "智能手机",
        "region": "中国",
        "time_range": "2024-2025",
        "research_goal": "扫描主要竞品与定位差异",
        "target_audience": "产品团队",
        "exclusion_scope": "不包含海外渠道",
        "report_template": "competitive_scan",
        "created_by": "user-1",
    }

    response = client.post("/api/v1/research-tasks", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["report_template"] == "competitive_scan"
    task = session.get(ResearchTask, UUID(body["task_id"]))
    assert task.report_template.value == "competitive_scan"

    app.dependency_overrides.clear()


def test_get_research_task_returns_workspace_and_base_fields(session):
    app.dependency_overrides[get_db] = get_test_db(session)

    payload = {
        "industry_name": "新能源",
        "region": "中国",
        "time_range": "2024-2025",
        "research_goal": "评估行业机会",
        "target_audience": "投资团队",
        "exclusion_scope": "不包含海外市场",
        "created_by": "user-1",
    }
    create_response = client.post("/api/v1/research-tasks", json=payload)
    task_id = create_response.json()["task_id"]

    response = client.get(f"/api/v1/research-tasks/{task_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["task_id"] == task_id
    assert UUID(body["workspace_id"])
    assert body["industry_name"] == payload["industry_name"]
    assert body["status"] == "planning"
    assert body["report_template"] == "industry_entry"

    app.dependency_overrides.clear()


def test_list_research_tasks_returns_recent_tasks(session):
    app.dependency_overrides[get_db] = get_test_db(session)

    payload = {
        "industry_name": "新能源",
        "region": "中国",
        "time_range": "2024-2025",
        "research_goal": "评估行业机会",
        "target_audience": "投资团队",
        "exclusion_scope": "不包含海外市场",
        "created_by": "user-1",
    }
    create_response = client.post("/api/v1/research-tasks", json=payload)
    task_id = create_response.json()["task_id"]

    response = client.get("/api/v1/research-tasks")

    assert response.status_code == 200
    body = response.json()
    assert body[0]["task_id"] == task_id
    assert UUID(body[0]["workspace_id"])
    assert body[0]["industry_name"] == payload["industry_name"]
    assert body[0]["region"] == payload["region"]
    assert body[0]["time_range"] == payload["time_range"]
    assert body[0]["report_template"] == "industry_entry"
    assert body[0]["status"] == "planning"
    assert body[0]["workflow_summary"]["stage"] == "planning"
    assert body[0]["workflow_summary"]["stage_label"] == "研究计划生成"
    assert body[0]["workflow_summary"]["progress_percent"] == 15
    assert body[0]["workflow_summary"]["counts"]["source_count"] == 0
    assert body[0]["workflow_summary"]["latest"]["plan_id"] is None
    assert body[0]["workflow_summary"]["next_step"]["key"] == "inspect_plan"

    app.dependency_overrides.clear()


def test_list_research_tasks_returns_workflow_summary_for_delivered_task(session):
    app.dependency_overrides[get_db] = get_test_db(session)

    payload = {
        "industry_name": "新能源",
        "region": "中国",
        "time_range": "2024-2025",
        "research_goal": "评估行业机会",
        "target_audience": "投资团队",
        "exclusion_scope": "不包含海外市场",
        "created_by": "user-1",
    }
    create_response = client.post("/api/v1/research-tasks", json=payload)
    task_id = UUID(create_response.json()["task_id"])
    task = session.get(ResearchTask, task_id)
    plan = ResearchPlan(task=task, status="confirmed")
    source = Source(
        workspace=task.workspace,
        task=task,
        source_type="url",
        source_name="国家统计局",
        source_url="https://www.stats.gov.cn/report.html",
        license_status="public",
        access_method="web_fetch",
        tier="tier_1",
        status="ready",
        created_by="user-1",
    )
    evidence = Evidence(
        workspace=task.workspace,
        task=task,
        source=source,
        evidence_type="metric",
        subject="市场规模",
        evidence_text="2024 年市场规模达到 1.2 万亿元。",
        quote="2024 年市场规模达到 1.2 万亿元。",
        metric_name="市场规模",
        value_text="1.2 万亿元",
        numeric_value=1.2,
        unit="万亿元",
        source_location="第 1 行",
        fingerprint="fingerprint-1",
        created_by="user-1",
    )
    draft = ReportDraft(
        workspace=task.workspace,
        task=task,
        version=1,
        title="新能源汽车行业进入研究报告初稿",
        status="ready",
        markdown="# 初稿",
        sections=[{"section_id": "summary", "title": "摘要"}],
        evidence_ids=[str(evidence.evidence_id)],
        chart_suggestions=[{"chart_id": "metric_table", "chart_type": "table"}],
        coverage={"coverage_percent": 100},
        created_by="user-1",
    )
    citation = CitationTrace(
        workspace=task.workspace,
        task=task,
        draft=draft,
        evidence=evidence,
        source=source,
        citation_key="summary-C1::fingerprint-1",
        citation_label="R1.1",
        section_id="summary",
        section_title="摘要",
        claim_id="summary-C1",
        claim_type="fact",
        claim_text="市场规模方面，市场规模为 1.2 万亿元。",
        claim_status="supported",
        support_status="direct_support",
        support_score=90,
        support_reason="Evidence 可直接支撑该 Claim。",
        quote_excerpt="2024 年市场规模达到 1.2 万亿元。",
        source_location="第 1 行",
        source_name="国家统计局",
        source_snapshot={"source_name": "国家统计局"},
        evidence_snapshot={"subject": "市场规模"},
        sort_order=1,
        created_by="user-1",
    )
    review = ReviewRecord(
        workspace=task.workspace,
        task=task,
        draft=draft,
        status="passed",
        score=92,
        decision_reason="质量门禁通过。",
        citation_coverage_percent=100,
        direct_support_percent=100,
        weak_support_percent=0,
        claim_count=1,
        citation_count=1,
        blocker_count=0,
        warning_count=0,
        input_fingerprint="review-fingerprint",
        thresholds={"min_citation_coverage_percent": 85},
        checks=[{"check_id": "citation_coverage", "status": "passed"}],
        findings=[],
        section_reviews=[{"section_id": "summary"}],
        required_actions=[],
        created_by="critic-1",
    )
    export = ExportRecord(
        workspace=task.workspace,
        task=task,
        draft=draft,
        quality_review=review,
        status="ready",
        export_format="pdf_zip",
        package_path="storage/exports/example.zip",
        package_size_bytes=1024,
        package_checksum="a" * 64,
        manifest={"manifest_version": "f9_version_export_manifest_v1"},
        included_artifacts=[{"path": "report.pdf", "kind": "report_pdf"}],
        export_metadata={"generator_version": "traceable_version_export_v2"},
        created_by="user-1",
    )
    agent_run = AgentRun(task=task, agent_id="LeadWriter", status="succeeded")
    session.add_all([plan, source, evidence, draft, citation, review, export, agent_run])
    session.commit()

    response = client.get("/api/v1/research-tasks")

    assert response.status_code == 200
    item = response.json()[0]
    summary = item["workflow_summary"]
    assert summary["stage"] == "delivered"
    assert summary["stage_label"] == "交付包已生成"
    assert summary["progress_percent"] == 100
    assert summary["counts"]["source_count"] == 1
    assert summary["counts"]["ready_source_count"] == 1
    assert summary["counts"]["evidence_count"] == 1
    assert summary["counts"]["draft_count"] == 1
    assert summary["counts"]["chart_count"] == 1
    assert summary["counts"]["citation_count"] == 1
    assert summary["counts"]["quality_review_count"] == 1
    assert summary["counts"]["export_count"] == 1
    assert summary["counts"]["agent_run_count"] == 1
    assert summary["latest"]["plan_id"] == str(plan.plan_id)
    assert summary["latest"]["plan_status"] == "confirmed"
    assert summary["latest"]["draft_id"] == str(draft.draft_id)
    assert summary["latest"]["draft_version"] == 1
    assert summary["latest"]["quality_review_id"] == str(review.review_id)
    assert summary["latest"]["quality_review_status"] == "passed"
    assert summary["latest"]["quality_score"] == 92
    assert summary["latest"]["export_id"] == str(export.export_id)
    assert summary["latest"]["export_format"] == "pdf_zip"
    assert summary["next_step"]["key"] == "open_export"
    assert summary["next_step"]["target"] == "draft"

    app.dependency_overrides.clear()


def test_get_shared_workspace_returns_pool_statuses(session):
    app.dependency_overrides[get_db] = get_test_db(session)

    payload = {
        "industry_name": "新能源",
        "region": "中国",
        "time_range": "2024-2025",
        "research_goal": "评估行业机会",
        "target_audience": "投资团队",
        "exclusion_scope": "不包含海外市场",
        "created_by": "user-1",
    }
    create_response = client.post("/api/v1/research-tasks", json=payload)
    workspace_id = create_response.json()["workspace_id"]

    response = client.get(f"/api/v1/shared-workspaces/{workspace_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["workspace_id"] == workspace_id
    assert body["init_status"] == "ready"
    assert body["failure_reason"] is None
    assert body["source_pool_status"] == "empty"
    assert body["evidence_pool_status"] == "empty"
    assert body["draft_pool_status"] == "empty"
    assert body["chart_pool_status"] == "empty"
    assert body["review_record_status"] == "empty"

    app.dependency_overrides.clear()


def test_create_research_task_validates_required_fields(session):
    app.dependency_overrides[get_db] = get_test_db(session)

    response = client.post("/api/v1/research-tasks", json={"industry_name": "新能源"})

    assert response.status_code == 422

    app.dependency_overrides.clear()


def test_delete_research_task_removes_related_rows_and_storage(session, tmp_path, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    storage_root = tmp_path / "storage"
    monkeypatch.setattr("app.services.research_task_service.resolve_storage_root", lambda: storage_root)

    try:
        task, draft, evidence_map = create_task_workspace_and_draft(session)
        task_id = task.task_id
        workspace_id = task.workspace.workspace_id
        source = evidence_map["direct"].source

        plan = ResearchPlan(task=task, status=PlanStatus.CONFIRMED)
        plan_confirmation = PlanConfirmation(
            task=task,
            plan=plan,
            action=ConfirmationAction.CONFIRM,
            comment="ok",
            confirmed_by="reviewer-1",
        )
        review_record = ReviewRecord(
            workspace=task.workspace,
            task=task,
            draft=draft,
            status=QualityReviewStatus.PASSED,
            score=92,
            decision_reason="pass",
            citation_coverage_percent=100,
            direct_support_percent=100,
            weak_support_percent=0,
            claim_count=1,
            citation_count=1,
            blocker_count=0,
            warning_count=0,
            input_fingerprint="review-fingerprint",
            thresholds={"min_citation_coverage_percent": 85},
            checks=[],
            findings=[],
            section_reviews=[],
            required_actions=[],
            created_by="critic-1",
        )
        human_review = HumanReview(
            workspace=task.workspace,
            task=task,
            source_draft=draft,
            result_draft=None,
            quality_review=None,
            status=HumanReviewStatus.APPLIED,
            revision_mode=HumanReviewRevisionMode.MANUAL_EDIT,
            reviewer_id="reviewer-1",
            section_id="summary",
            instruction="revise summary",
            original_section_snapshot={},
            revised_section_snapshot={},
            required_actions_snapshot=[],
            change_summary="applied",
            created_by="reviewer-1",
        )
        export_record = ExportRecord(
            workspace=task.workspace,
            task=task,
            draft=draft,
            quality_review=None,
            human_review=None,
            status="ready",
            export_format=ExportFormat.MARKDOWN_ZIP,
            package_path=str(storage_root / "exports" / str(task.task_id) / "report.zip"),
            package_size_bytes=128,
            package_checksum="a" * 64,
            manifest={"manifest_version": "test"},
            included_artifacts=[],
            export_metadata={"generated_by": "test"},
            created_by="exporter-1",
        )
        agent_run = AgentRun(task=task, agent_id="ChiefArchitect", status="succeeded")
        citation_trace = CitationTrace(
            workspace=task.workspace,
            task=task,
            draft=draft,
            evidence=evidence_map["direct"],
            source=source,
            citation_key="summary-C1::test",
            citation_label="R1.1",
            section_id="summary",
            section_title="摘要",
            claim_id="summary-C1",
            claim_type="fact",
            claim_text="市场规模达到 1.2 万亿元。",
            claim_status="supported",
            support_status="direct_support",
            support_score=90,
            support_reason="direct evidence",
            quote_excerpt="2024 年市场规模达到 1.2 万亿元。",
            source_location="第1行",
            source_name="样例来源",
            source_snapshot={"source_name": "样例来源"},
            evidence_snapshot={"subject": "市场规模"},
            sort_order=1,
            created_by="trace-user",
        )
        source_run = SourceDiscoveryRun(
            workspace=task.workspace,
            task=task,
            provider="bocha",
            status=SourceDiscoveryRunStatus.COMPLETED,
            query="新能源",
            freshness=None,
            requested_count=5,
            returned_count=1,
            imported_count=1,
            failed_count=0,
            search_summary="summary",
            raw_response={"items": []},
            run_metadata={"created_by": "user-1"},
            created_by="user-1",
        )
        source_candidate = SourceDiscoveryCandidate(
            run=source_run,
            workspace=task.workspace,
            task=task,
            status=SourceDiscoveryCandidateStatus.CANDIDATE,
            title="候选来源",
            url="https://example.com/candidate",
            normalized_url="https://example.com/candidate",
            site_name="Example",
            snippet="snippet",
            summary="summary",
            published_at=None,
            rank=1,
            score=80,
            source_tier_hint="tier_3",
            license_status_hint="public",
            import_error=None,
            raw_candidate={"title": "候选来源"},
            candidate_metadata={"created_by": "user-1"},
            created_by="user-1",
        )
        artifact = WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type="knowledge_graph_snapshot",
            owner_agent_id="LeadWriter",
            status=WorkspaceArtifactStatus.READY,
            artifact_metadata={"snapshot_path": str(storage_root / "knowledge-graphs" / str(task.task_id) / "snapshot.json")},
        )
        graph = KnowledgeGraph(
            workspace=task.workspace,
            task=task,
            draft=draft,
            snapshot_artifact=artifact,
            draft_version=draft.version,
            graph_version="knowledge_graph_v1",
            graph_fingerprint="f" * 64,
            generated_at=datetime.now(timezone.utc),
            enrichment_mode="rule_based",
            warnings=[],
            summary={"node_count": 1, "edge_count": 1, "entity_count": 0, "relation_count": 1, "chart_count": 0},
            created_by="graph-user",
        )
        KnowledgeGraphNodeRecord(
            graph=graph,
            node_key="node-1",
            node_type="claim",
            entity_id=None,
            label="Claim",
            title="Claim",
            subtitle=None,
            status="ready",
            score=100,
            group_name=None,
            aliases=[],
            provenance=[],
            node_metadata={},
        )
        KnowledgeGraphEdgeRecord(
            graph=graph,
            edge_key="edge-1",
            source_node_key="node-1",
            target_node_key="node-1",
            edge_type="supports",
            status="ready",
            label="supports",
            score=100,
            edge_metadata={},
        )

        session.add_all(
            [
                plan,
                plan_confirmation,
                review_record,
                human_review,
                export_record,
                agent_run,
                citation_trace,
                source_run,
                source_candidate,
                artifact,
                graph,
            ]
        )
        session.commit()

        source_dir = storage_root / "sources" / str(task_id) / str(source.source_id)
        report_dir = storage_root / "reports" / str(task_id)
        chart_dir = storage_root / "charts" / str(task_id) / f"draft-v{draft.version}"
        export_dir = storage_root / "exports" / str(task_id)
        knowledge_graph_dir = storage_root / "knowledge-graphs" / str(task_id)
        for directory, filename in [
            (source_dir, "parsed.md"),
            (report_dir, f"draft-v{draft.version}.md"),
            (chart_dir, "chart-1.svg"),
            (export_dir, "report.zip"),
            (knowledge_graph_dir, "snapshot.json"),
        ]:
            directory.mkdir(parents=True, exist_ok=True)
            (directory / filename).write_text("test", encoding="utf-8")

        response = client.delete(f"/api/v1/research-tasks/{task_id}")

        assert response.status_code == 200
        body = response.json()
        assert body["task_id"] == str(task_id)
        assert body["status"] == "deleted"
        assert body["message"] == "research task permanently deleted"

        session.expire_all()
        assert session.get(ResearchTask, task_id) is None
        assert session.get(SharedWorkspace, workspace_id) is None

        for model in [ResearchPlan, Source, SourceDiscoveryRun, Evidence, ReportDraft, CitationTrace, ReviewRecord, HumanReview, ExportRecord, AgentRun, WorkspaceArtifact, KnowledgeGraph]:
            assert session.scalars(select(model).where(model.task_id == task_id)).all() == []
        assert session.scalars(select(PlanConfirmation).where(PlanConfirmation.task_id == task_id)).all() == []
        assert session.scalars(select(SourceDiscoveryCandidate).where(SourceDiscoveryCandidate.task_id == task_id)).all() == []
        assert session.scalars(select(KnowledgeGraphNodeRecord)).all() == []
        assert session.scalars(select(KnowledgeGraphEdgeRecord)).all() == []

        assert not source_dir.exists()
        assert not report_dir.exists()
        assert not chart_dir.parent.exists()
        assert not export_dir.exists()
        assert not knowledge_graph_dir.exists()
    finally:
        app.dependency_overrides.clear()
