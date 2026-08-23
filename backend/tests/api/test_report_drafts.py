from __future__ import annotations

import json
import zipfile
from pathlib import Path
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.agent_run import AgentRun
from app.models.enums import PlanStatus, TaskStatus, WorkspaceArtifactStatus, WorkspaceInitStatus, WorkspacePoolStatus
from app.models.evidence import Evidence
from app.models.operation_log import OperationLog
from app.models.report_draft import ReportDraft
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.source import Source
from app.models.workspace_artifact import WorkspaceArtifact
from app.services.report_draft_service import build_claims

client = TestClient(app)


def test_scope_method_section_does_not_emit_placeholder_claim():
    assert build_claims("scope_method", [], {}) == []


def test_empty_evidence_business_section_still_emits_missing_evidence_claim():
    claims = build_claims("market_growth", [], {})

    assert len(claims) == 1
    assert claims[0]["claim_id"] == "market_growth-C1"
    assert claims[0]["status"] == "needs_evidence"
    assert claims[0]["evidence_ids"] == []


def get_test_db(session):
    def _get_db():
        yield session

    return _get_db


def create_task_with_workspace(session, *, plan_status: PlanStatus = PlanStatus.CONFIRMED, report_template: str = "industry_entry") -> ResearchTask:
    task = ResearchTask(
        industry_name="新能源汽车",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业进入机会",
        target_audience="战略团队",
        exclusion_scope="不包含投资建议",
        report_template=report_template,
        created_by="user-1",
        status=TaskStatus.INGESTING,
    )
    workspace = SharedWorkspace(
        task=task,
        init_status=WorkspaceInitStatus.READY,
        source_pool_status=WorkspacePoolStatus.ACTIVE,
        evidence_pool_status=WorkspacePoolStatus.ACTIVE,
        pool_statuses={
            "source": WorkspacePoolStatus.ACTIVE.value,
            "evidence": WorkspacePoolStatus.ACTIVE.value,
            "draft": WorkspacePoolStatus.EMPTY.value,
            "chart": WorkspacePoolStatus.EMPTY.value,
            "review": WorkspacePoolStatus.EMPTY.value,
        },
    )
    plan = ResearchPlan(
        task=task,
        status=plan_status,
        hypotheses=[{"id": "H1", "statement": "市场增长"}],
        outline={"sections": ["摘要", "市场规模", "竞争格局"]},
        agent_split={"LeadWriter": "生成报告初稿"},
        stage_plan=[{"phase": 5, "label": "报告初稿"}],
    )
    session.add_all([task, workspace, plan])
    session.commit()
    return task


def create_source(session, task: ResearchTask) -> Source:
    source = Source(
        workspace=task.workspace,
        task=task,
        source_type="file",
        source_name="行业白皮书",
        publisher="用户资料库",
        license_status="user_uploaded",
        access_method="upload",
        tier="tier_1",
        status="ready",
        source_metadata={"parser": "plain_text"},
        created_by="user-1",
    )
    session.add(source)
    session.commit()
    return source


def add_evidence(session, task: ResearchTask, source: Source) -> list[Evidence]:
    rows = [
        ("市场规模", "metric", "市场规模", "1.2 万亿元", 1.2, "万亿元", "2024 年中国新能源汽车市场规模达到 1.2 万亿元。"),
        ("增长趋势", "metric", "同比", "18%", 18, "%", "2024 年中国新能源汽车市场规模同比增长 18%。"),
        ("竞争格局", "metric", "CR3", "62%", 62, "%", "头部企业 CR3 份额达到 62%。"),
        ("政策监管", "claim", None, None, None, None, "政策继续强调充电基础设施与消费促进。"),
        ("基础设施", "metric", "充电桩", "860 万台", 860, "万台", "全国充电基础设施保有量在 2024 年达到 860 万台。"),
        ("用户需求", "claim", None, None, None, None, "消费者对续航和补能便利性仍保持高关注。"),
    ]
    evidence_items: list[Evidence] = []
    for index, (subject, evidence_type, metric_name, value_text, numeric_value, unit, text) in enumerate(rows, start=1):
        evidence = Evidence(
            workspace=task.workspace,
            task=task,
            source=source,
            evidence_type=evidence_type,
            subject=subject,
            evidence_text=text,
            quote=text,
            metric_name=metric_name,
            value_text=value_text,
            numeric_value=numeric_value,
            unit=unit,
            region="中国",
            time_range="2024",
            source_location=f"第 {index} 行",
            confidence_score=90 - index,
            status="extracted",
            fingerprint=f"draft-fingerprint-{index}",
            evidence_metadata={"extractor_version": "test"},
            created_by="user-1",
        )
        session.add(evidence)
        evidence_items.append(evidence)
    session.commit()
    return evidence_items


def test_generate_report_draft_creates_versioned_markdown_artifacts_and_updates_workspace(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    export_path: Path | None = None
    task = create_task_with_workspace(session)
    source = create_source(session, task)
    evidence = add_evidence(session, task, source)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/generate",
        json={"created_by": "writer-1", "max_evidence_per_section": 3},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["created"] is True
    assert body["evidence_count"] == len(evidence)
    assert body["sections_ready_count"] >= 7
    assert body["chart_count"] >= 3

    draft = body["draft"]
    assert draft["version"] == 1
    assert draft["status"] in {"ready", "needs_evidence"}
    assert "数据截止时间" in draft["markdown"]
    assert "证据引用清单" in draft["markdown"]
    assert len(draft["sections"]) == 9
    assert all(section["status"] in {"ready", "needs_evidence"} for section in draft["sections"])
    assert any(claim["evidence_ids"] for section in draft["sections"] for claim in section["claims"])
    assert draft["coverage"]["used_evidence_count"] > 0
    first_chart = draft["chart_suggestions"][0]
    assert first_chart["status"] == "ready"
    assert first_chart["artifact_id"]
    assert first_chart["preview_url"].endswith(f"/charts/{first_chart['chart_id']}/svg")
    assert first_chart["data_url"].endswith(f"/charts/{first_chart['chart_id']}/data")
    assert len(first_chart["asset_checksum"]) == 64
    assert len(first_chart["data_checksum"]) == 64
    assert first_chart["data_points"]
    assert first_chart["interpretation"]["summary"]
    assert first_chart["interpretation"]["key_observations"]
    assert first_chart["interpretation"]["review_notes"]
    assert first_chart["interpretation"]["data_profile"]["evidence_count"] == len(first_chart["evidence_ids"])
    assert Path(first_chart["asset_path"]).exists()
    assert Path(first_chart["data_path"]).exists()
    assert "解读：" in draft["markdown"]

    svg_response = client.get(first_chart["preview_url"])
    data_response = client.get(first_chart["data_url"])
    assert svg_response.status_code == 200
    assert svg_response.headers["content-type"].startswith("image/svg+xml")
    assert svg_response.text.startswith("<svg")
    assert data_response.status_code == 200
    chart_data = data_response.json()
    assert chart_data["chart_id"] == first_chart["chart_id"]
    assert chart_data["data_points"][0]["evidence_id"]
    assert chart_data["interpretation"]["summary"] == first_chart["interpretation"]["summary"]

    session.refresh(task.workspace)
    assert task.workspace.draft_pool_status == WorkspacePoolStatus.ACTIVE
    assert task.workspace.chart_pool_status == WorkspacePoolStatus.ACTIVE
    assert task.workspace.pool_statuses["draft"] == WorkspacePoolStatus.ACTIVE.value
    assert task.workspace.pool_statuses["chart"] == WorkspacePoolStatus.ACTIVE.value

    report_artifact = session.scalars(
        select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "report_draft_markdown")
    ).one()
    assert report_artifact.artifact_metadata["version"] == 1
    assert report_artifact.artifact_metadata["draft_id"] == draft["draft_id"]

    chart_artifacts = session.scalars(select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "chart_draft")).all()
    assert len(chart_artifacts) == body["chart_count"]
    assert all(artifact.status == WorkspaceArtifactStatus.READY for artifact in chart_artifacts)
    assert all(Path(artifact.artifact_metadata["asset_path"]).exists() for artifact in chart_artifacts)
    assert all(artifact.artifact_metadata["interpretation"]["summary"] for artifact in chart_artifacts)

    log = session.scalars(select(OperationLog).where(OperationLog.task_id == task.task_id, OperationLog.action == "report_draft_generated")).one()
    assert log.details["version"] == 1
    assert log.details["report_artifact_id"] == str(report_artifact.artifact_id)
    export_response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{draft['draft_id']}/exports",
        json={"require_quality_passed": False, "include_quality_review": False, "created_by": "exporter-1"},
    )
    assert export_response.status_code == 201
    export = export_response.json()["export"]
    export_path = Path(export["package_path"])
    chart_svg = f"charts/{first_chart['chart_id']}.svg"
    chart_data_file = f"charts/{first_chart['chart_id']}.json"
    chart_svg_artifact = next(item for item in export["included_artifacts"] if item["path"] == chart_svg)
    chart_data_artifact = next(item for item in export["included_artifacts"] if item["path"] == chart_data_file)
    assert chart_svg_artifact["kind"] == "chart_svg"
    assert chart_data_artifact["kind"] == "chart_data"
    with zipfile.ZipFile(export_path) as archive:
        names = set(archive.namelist())
        assert {chart_svg, chart_data_file}.issubset(names)
        manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
        draft_snapshot = json.loads(archive.read("draft.json").decode("utf-8"))
        chart_asset_snapshot = json.loads(archive.read(chart_data_file).decode("utf-8"))
        assert manifest["provenance_counts"]["chart_interpretation_count"] == body["chart_count"]
        assert manifest["chart_interpretations"][0]["summary"] == first_chart["interpretation"]["summary"]
        assert draft_snapshot["chart_suggestions"][0]["interpretation"]["summary"] == first_chart["interpretation"]["summary"]
        assert chart_asset_snapshot["chart_id"] == first_chart["chart_id"]
        assert chart_asset_snapshot["interpretation"]["summary"] == first_chart["interpretation"]["summary"]
    if export_path and export_path.exists():
        export_path.unlink()
    app.dependency_overrides.clear()


def test_update_report_draft_chart_rewrites_assets_markdown_and_export_manifest(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    export_path: Path | None = None
    task = create_task_with_workspace(session)
    source = create_source(session, task)
    add_evidence(session, task, source)
    generated = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/generate", json={"created_by": "writer-1"}).json()["draft"]
    original_chart = generated["chart_suggestions"][0]
    original_data_checksum = original_chart["data_checksum"]
    point_updates = []
    for index, point in enumerate(original_chart["data_points"]):
        point_updates.append(
            {
                "evidence_id": point["evidence_id"],
                "included": index < 2,
                "label": f"Edited point {index + 1}",
                "value_text": "99%" if index == 0 else point.get("value_text"),
                "numeric_value": 99 if index == 0 else point.get("numeric_value"),
                "unit": "%" if index == 0 else point.get("unit"),
                "region": point.get("region"),
                "time_range": point.get("time_range"),
                "source_name": point.get("source_name"),
                "source_location": point.get("source_location"),
            }
        )

    update_response = client.patch(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{generated['draft_id']}/charts/{original_chart['chart_id']}",
        json={
            "title": "Edited Chart Title",
            "chart_type": "bar",
            "description": "Edited chart description for review.",
            "unit": "%",
            "data_points": point_updates,
            "interpretation": {
                "summary": "Manual chart interpretation for export review.",
                "key_observations": ["Manual observation"],
                "review_notes": ["Manual review note"],
            },
            "edit_note": "Tighten chart for management review.",
            "edited_by": "chart-editor-1",
        },
    )

    assert update_response.status_code == 200
    result = update_response.json()
    assert result["updated"] is True
    chart = result["chart"]
    assert chart["title"] == "Edited Chart Title"
    assert chart["chart_type"] == "bar"
    assert chart["edit_revision"] == 1
    assert chart["last_edited_by"] == "chart-editor-1"
    assert chart["interpretation"]["summary"] == "Manual chart interpretation for export review."
    assert chart["interpretation"]["generator_version"] == "manual_chart_edit_v1"
    assert len(chart["data_points"]) == min(2, len(original_chart["data_points"]))
    assert chart["data_points"][0]["label"] == "Edited point 1"
    assert chart["data_points"][0]["numeric_value"] == 99
    assert chart["data_checksum"] != original_data_checksum
    assert "Edited Chart Title" in result["draft"]["markdown"]
    assert "Manual chart interpretation for export review." in result["draft"]["markdown"]
    assert result["draft"]["metadata"]["chart_edit_count"] == 1

    data_response = client.get(chart["data_url"])
    assert data_response.status_code == 200
    chart_data = data_response.json()
    assert chart_data["title"] == "Edited Chart Title"
    assert chart_data["edit_revision"] == 1
    assert chart_data["last_edited_by"] == "chart-editor-1"
    assert chart_data["interpretation"]["summary"] == "Manual chart interpretation for export review."

    artifact = session.get(WorkspaceArtifact, UUID(chart["artifact_id"]))
    assert artifact is not None
    assert artifact.artifact_metadata["title"] == "Edited Chart Title"
    assert artifact.artifact_metadata["edit_revision"] == 1
    assert artifact.artifact_metadata["last_edited_by"] == "chart-editor-1"

    log = session.scalars(select(OperationLog).where(OperationLog.task_id == task.task_id, OperationLog.action == "chart_suggestion_updated")).one()
    assert log.actor_id == "chart-editor-1"
    assert "title" in log.details["changed_fields"]
    assert log.details["chart_artifact_id"] == chart["artifact_id"]
    agent_run = next(
        run
        for run in session.scalars(select(AgentRun).where(AgentRun.task_id == task.task_id)).all()
        if run.output_summary.get("action") == "chart_asset_regeneration"
    )
    assert agent_run.output_summary["generator_version"] == "manual_chart_edit_v1"

    export_response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/{generated['draft_id']}/exports",
        json={"require_quality_passed": False, "include_quality_review": False, "created_by": "exporter-1"},
    )
    assert export_response.status_code == 201
    export = export_response.json()["export"]
    export_path = Path(export["package_path"])
    with zipfile.ZipFile(export_path) as archive:
        manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
        draft_snapshot = json.loads(archive.read("draft.json").decode("utf-8"))
        chart_asset_snapshot = json.loads(archive.read(f"charts/{chart['chart_id']}.json").decode("utf-8"))
        manifest_entry = next(item for item in manifest["chart_interpretations"] if item["chart_id"] == chart["chart_id"])
        assert manifest_entry["summary"] == "Manual chart interpretation for export review."
        assert manifest_entry["edit_revision"] == 1
        assert manifest_entry["last_edited_by"] == "chart-editor-1"
        assert draft_snapshot["chart_suggestions"][0]["title"] == "Edited Chart Title"
        assert chart_asset_snapshot["title"] == "Edited Chart Title"
        assert chart_asset_snapshot["edit_revision"] == 1
    if export_path and export_path.exists():
        export_path.unlink()
    app.dependency_overrides.clear()


def test_generate_report_draft_uses_selected_policy_template(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_task_with_workspace(session, report_template="policy_impact")
    source = create_source(session, task)
    add_evidence(session, task, source)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/drafts/generate",
        json={"created_by": "writer-1", "max_evidence_per_section": 4},
    )

    assert response.status_code == 201
    draft = response.json()["draft"]
    section_ids = {section["section_id"] for section in draft["sections"]}
    chart_ids = {chart["chart_id"] for chart in draft["chart_suggestions"]}

    assert draft["title"] == "新能源汽车政策影响分析报告初稿"
    assert draft["metadata"]["report_template"] == "policy_impact"
    assert draft["metadata"]["template_name"] == "政策影响分析"
    assert draft["coverage"]["report_template"] == "policy_impact"
    assert "报告模板：政策影响分析" in draft["markdown"]
    assert "policy_baseline" in section_ids
    assert "response_plan" in section_ids
    assert "policy_timeline" in chart_ids
    assert "policy_impact_network" in chart_ids
    assert all(chart["report_template"] == "policy_impact" for chart in draft["chart_suggestions"])

    app.dependency_overrides.clear()


def test_report_draft_idempotency_includes_template_key(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_task_with_workspace(session)
    source = create_source(session, task)
    add_evidence(session, task, source)

    first = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/generate", json={"created_by": "writer-1"})
    task.report_template = "competitive_scan"
    session.commit()
    second = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/generate", json={"created_by": "writer-1"})

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["created"] is True
    assert second.json()["created"] is True
    assert second.json()["draft"]["version"] == 2
    assert second.json()["draft"]["metadata"]["report_template"] == "competitive_scan"
    assert "竞品格局与玩家分层" in {section["title"] for section in second.json()["draft"]["sections"]}

    app.dependency_overrides.clear()


def test_generate_report_draft_marks_sparse_sections_as_needing_evidence(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_task_with_workspace(session)
    source = create_source(session, task)
    session.add(
        Evidence(
            workspace=task.workspace,
            task=task,
            source=source,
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
            confidence_score=90,
            status="extracted",
            fingerprint="sparse-draft-fingerprint-1",
            evidence_metadata={"extractor_version": "test"},
            created_by="user-1",
        )
    )
    session.commit()

    response = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/generate", json={})

    assert response.status_code == 201
    draft = response.json()["draft"]
    assert draft["status"] == "needs_evidence"
    assert any(section["status"] == "needs_evidence" and section["missing_evidence_note"] for section in draft["sections"])
    assert "待补证" in draft["markdown"]
    app.dependency_overrides.clear()


def test_report_draft_generation_is_idempotent_until_forced(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_task_with_workspace(session)
    source = create_source(session, task)
    add_evidence(session, task, source)

    first = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/generate", json={"created_by": "writer-1"})
    second = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/generate", json={"created_by": "writer-1"})
    forced = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/generate", json={"created_by": "writer-1", "force": True})

    assert first.status_code == 201
    assert second.status_code == 201
    assert forced.status_code == 201
    assert first.json()["created"] is True
    assert second.json()["created"] is False
    assert first.json()["draft"]["draft_id"] == second.json()["draft"]["draft_id"]
    assert forced.json()["created"] is True
    assert forced.json()["draft"]["version"] == 2
    assert len(session.scalars(select(ReportDraft).where(ReportDraft.task_id == task.task_id)).all()) == 2
    app.dependency_overrides.clear()


def test_list_latest_and_get_report_draft(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_task_with_workspace(session)
    source = create_source(session, task)
    add_evidence(session, task, source)
    generated = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/generate", json={}).json()["draft"]

    list_response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts")
    latest_response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/latest")
    get_response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/{generated['draft_id']}")

    assert list_response.status_code == 200
    assert latest_response.status_code == 200
    assert get_response.status_code == 200
    assert list_response.json()[0]["draft_id"] == generated["draft_id"]
    assert latest_response.json()["draft_id"] == generated["draft_id"]
    assert get_response.json()["draft_id"] == generated["draft_id"]
    app.dependency_overrides.clear()


def test_generate_report_draft_requires_evidence_and_marks_draft_pool_blocked(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_task_with_workspace(session)

    response = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/generate", json={})

    assert response.status_code == 409
    assert "证据池为空" in response.json()["detail"]
    session.refresh(task.workspace)
    assert task.workspace.draft_pool_status == WorkspacePoolStatus.BLOCKED
    assert task.workspace.pool_statuses["draft"] == WorkspacePoolStatus.BLOCKED.value
    app.dependency_overrides.clear()


def test_generate_report_draft_requires_confirmed_plan(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_task_with_workspace(session, plan_status=PlanStatus.WAITING_CONFIRMATION)
    source = create_source(session, task)
    add_evidence(session, task, source)

    response = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/generate", json={})

    assert response.status_code == 409
    assert response.json()["detail"] == "研究计划尚未确认，不能生成报告初稿。"
    assert session.scalars(select(ReportDraft).where(ReportDraft.task_id == task.task_id)).first() is None
    app.dependency_overrides.clear()


def test_report_draft_endpoints_return_404_for_missing_task_or_draft(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_task_with_workspace(session)
    missing_id = UUID("550e8400-e29b-41d4-a716-446655440000")

    missing_task_response = client.get(f"/api/v1/research-tasks/{missing_id}/drafts")
    missing_latest_response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/latest")
    missing_draft_response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/{missing_id}")

    assert missing_task_response.status_code == 404
    assert missing_task_response.json()["detail"] == "未找到研究任务。"
    assert missing_latest_response.status_code == 404
    assert missing_latest_response.json()["detail"] == "暂无报告初稿，请先生成。"
    assert missing_draft_response.status_code == 404
    assert missing_draft_response.json()["detail"] == "报告初稿不存在。"
    app.dependency_overrides.clear()
