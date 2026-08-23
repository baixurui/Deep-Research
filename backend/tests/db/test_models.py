from __future__ import annotations

from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base
from app.models.agent_run import AgentRun
from app.models.citation_trace import CitationTrace
from app.models.evidence import Evidence
from app.models.export_record import ExportRecord
from app.models.human_review import HumanReview
from app.models.operation_log import OperationLog
from app.models.plan_confirmation import PlanConfirmation
from app.models.report_draft import ReportDraft
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.review_record import ReviewRecord
from app.models.shared_workspace import SharedWorkspace
from app.models.source import Source
from app.models.source_discovery import SourceDiscoveryCandidate, SourceDiscoveryRun
from app.models.workspace_artifact import WorkspaceArtifact


def test_research_task_defaults_to_created() -> None:
    task = ResearchTask(
        industry_name="新能源",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业机会",
        target_audience="投资团队",
        exclusion_scope="不包含海外市场",
        created_by="user-1",
    )

    assert task.status.value == "created"
    assert task.report_template.value == "industry_entry"


def test_research_task_can_have_one_shared_workspace() -> None:
    task = ResearchTask(
        industry_name="新能源",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业机会",
        target_audience="投资团队",
        exclusion_scope="不包含海外市场",
        created_by="user-1",
    )
    workspace = SharedWorkspace(task=task)

    assert task.workspace is workspace
    assert workspace.init_status.value == "pending"


def test_research_plan_stores_five_hypotheses_and_belongs_to_task() -> None:
    task = ResearchTask(
        industry_name="新能源",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业机会",
        target_audience="投资团队",
        exclusion_scope="不包含海外市场",
        created_by="user-1",
    )
    hypotheses = [{"id": index, "statement": f"假设 {index}"} for index in range(1, 6)]
    plan = ResearchPlan(
        task=task,
        hypotheses=hypotheses,
        outline={"sections": ["市场规模", "竞争格局"]},
        agent_split={"chief_architect": "规划"},
        stage_plan=["规划", "确认"],
    )

    assert plan.task is task
    assert len(plan.hypotheses) == 5
    assert plan.status.value == "draft"


def test_plan_confirmation_schema_accepts_only_supported_actions() -> None:
    from app.models.enums import ConfirmationAction
    from app.schemas.research_plan import PlanConfirmationCreate

    for action in ConfirmationAction:
        confirmation = PlanConfirmationCreate(
            plan_id="550e8400-e29b-41d4-a716-446655440000",
            action=action,
            comment="用户意见",
            confirmed_by="user-1",
        )
        assert confirmation.action is action


def test_key_foreign_key_relationships_are_declared() -> None:
    task = ResearchTask(
        industry_name="新能源",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业机会",
        target_audience="投资团队",
        exclusion_scope="不包含海外市场",
        created_by="user-1",
    )
    workspace = SharedWorkspace(task=task)
    plan = ResearchPlan(task=task)
    confirmation = PlanConfirmation(task=task, plan=plan, action="confirm", confirmed_by="user-1")
    source = Source(
        workspace=workspace,
        task=task,
        source_type="url",
        source_name="国家统计局",
        license_status="public",
        access_method="web_fetch",
        tier="tier_1",
        status="ready",
        created_by="user-1",
    )
    discovery_run = SourceDiscoveryRun(
        workspace=workspace,
        task=task,
        provider="bocha",
        status="completed",
        query="新能源汽车 2024 市场规模",
        requested_count=10,
        returned_count=1,
        created_by="user-1",
    )
    discovery_candidate = SourceDiscoveryCandidate(
        run=discovery_run,
        workspace=workspace,
        task=task,
        source=source,
        status="imported",
        title="国家统计局报告",
        url="https://www.stats.gov.cn/report.html",
        normalized_url="https://www.stats.gov.cn/report.html",
        site_name="国家统计局",
        snippet="公开统计数据。",
        rank=1,
        score=100,
        source_tier_hint="tier_1",
        license_status_hint="public",
        raw_candidate={"name": "国家统计局报告"},
        created_by="user-1",
    )
    run = AgentRun(task=task, agent_id="chief_architect")
    artifact = WorkspaceArtifact(workspace=workspace, task=task, artifact_type="outline")
    evidence = Evidence(
        workspace=workspace,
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
        workspace=workspace,
        task=task,
        version=1,
        title="新能源汽车行业进入研究报告初稿",
        status="needs_evidence",
        markdown="# 初稿",
        sections=[{"section_id": "summary", "title": "摘要"}],
        evidence_ids=[str(evidence.evidence_id)],
        chart_suggestions=[{"chart_id": "metric_table", "chart_type": "table"}],
        coverage={"coverage_percent": 100},
        created_by="user-1",
    )
    citation = CitationTrace(
        workspace=workspace,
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
        workspace=workspace,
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
    human_review = HumanReview(
        workspace=workspace,
        task=task,
        source_draft=draft,
        result_draft=draft,
        quality_review=review,
        status="applied",
        revision_mode="section_rerun",
        reviewer_id="reviewer-1",
        section_id="summary",
        instruction="删除无证据断言。",
        original_section_snapshot={"section_id": "summary"},
        revised_section_snapshot={"section_id": "summary", "claims": []},
        required_actions_snapshot=[{"action_id": "A1"}],
        change_summary="已完成人审修订。",
        created_by="reviewer-1",
    )
    export = ExportRecord(
        workspace=workspace,
        task=task,
        draft=draft,
        quality_review=review,
        human_review=human_review,
        status="ready",
        export_format="markdown_zip",
        package_path="storage/exports/example.zip",
        package_size_bytes=1024,
        package_checksum="a" * 64,
        manifest={"manifest_version": "f9_version_export_manifest_v1"},
        included_artifacts=[{"path": "report.md", "kind": "report_markdown"}],
        export_metadata={"generator_version": "traceable_version_export_v1"},
        created_by="user-1",
    )
    log = OperationLog(task=task, actor_id="user-1", action="create", target_type="task")

    assert confirmation.task is task
    assert confirmation.plan is plan
    assert source.task is task
    assert source.workspace is workspace
    assert discovery_run.task is task
    assert discovery_run.workspace is workspace
    assert discovery_candidate.run is discovery_run
    assert discovery_candidate.task is task
    assert discovery_candidate.workspace is workspace
    assert discovery_candidate.source is source
    assert run.task is task
    assert artifact.workspace is workspace
    assert artifact.task is task
    assert evidence.task is task
    assert evidence.workspace is workspace
    assert evidence.source is source
    assert draft.task is task
    assert draft.workspace is workspace
    assert citation.task is task
    assert citation.workspace is workspace
    assert citation.draft is draft
    assert citation.evidence is evidence
    assert citation.source is source
    assert review.task is task
    assert review.workspace is workspace
    assert review.draft is draft
    assert human_review.task is task
    assert human_review.workspace is workspace
    assert human_review.source_draft is draft
    assert human_review.result_draft is draft
    assert human_review.quality_review is review
    assert export.task is task
    assert export.workspace is workspace
    assert export.draft is draft
    assert export.quality_review is review
    assert export.human_review is human_review
    assert log.task is task


def test_all_required_tables_use_postgresql_jsonb_for_structured_fields() -> None:
    expected_columns = {
        "shared_workspaces": {"pool_statuses"},
        "research_plans": {"hypotheses", "outline", "agent_split", "stage_plan"},
        "sources": {"metadata"},
        "source_discovery_runs": {"raw_response", "metadata"},
        "source_discovery_candidates": {"raw_candidate", "metadata"},
        "evidence": {"metadata"},
        "report_drafts": {"sections", "evidence_ids", "chart_suggestions", "coverage", "metadata"},
        "citation_traces": {"source_snapshot", "evidence_snapshot", "metadata"},
        "review_records": {"thresholds", "checks", "findings", "section_reviews", "required_actions", "metadata"},
        "human_review_records": {"original_section_snapshot", "revised_section_snapshot", "required_actions_snapshot", "metadata"},
        "export_records": {"manifest", "included_artifacts", "metadata"},
        "agent_runs": {"input_summary", "output_summary"},
        "workspace_artifacts": {"metadata"},
        "operation_logs": {"details"},
    }

    for table_name, column_names in expected_columns.items():
        table = Base.metadata.tables[table_name]
        for column_name in column_names:
            assert isinstance(table.c[column_name].type, JSONB)


def test_all_domain_tables_are_present() -> None:
    assert {
        "research_tasks",
        "shared_workspaces",
        "research_plans",
        "plan_confirmations",
        "sources",
        "source_discovery_runs",
        "source_discovery_candidates",
        "evidence",
        "report_drafts",
        "citation_traces",
        "review_records",
        "human_review_records",
        "export_records",
        "agent_runs",
        "workspace_artifacts",
        "operation_logs",
    }.issubset(Base.metadata.tables)
