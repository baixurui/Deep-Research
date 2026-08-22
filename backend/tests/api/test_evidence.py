from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.enums import PlanStatus, SourceStatus, TaskStatus, WorkspaceInitStatus, WorkspacePoolStatus
from app.models.evidence import Evidence
from app.models.operation_log import OperationLog
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.models.source import Source
from app.models.workspace_artifact import WorkspaceArtifact

client = TestClient(app)


def get_test_db(session):
    def _get_db():
        yield session

    return _get_db


def create_confirmed_task(session) -> ResearchTask:
    task = ResearchTask(
        industry_name="新能源汽车",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业机会",
        target_audience="投资团队",
        exclusion_scope="不包含海外市场",
        created_by="user-1",
        status=TaskStatus.INGESTING,
    )
    workspace = SharedWorkspace(
        task=task,
        init_status=WorkspaceInitStatus.READY,
        source_pool_status=WorkspacePoolStatus.ACTIVE,
        pool_statuses={
            "source": WorkspacePoolStatus.ACTIVE.value,
            "evidence": WorkspacePoolStatus.EMPTY.value,
            "draft": WorkspacePoolStatus.EMPTY.value,
            "chart": WorkspacePoolStatus.EMPTY.value,
            "review": WorkspacePoolStatus.EMPTY.value,
        },
    )
    plan = ResearchPlan(
        task=task,
        status=PlanStatus.CONFIRMED,
        hypotheses=[{"id": "H1", "statement": "行业规模增长"}],
        outline={"sections": ["行业概览"]},
        agent_split={"ChiefArchitect": "规划"},
        stage_plan=[{"phase": 1, "label": "资料接入"}],
    )
    session.add_all([task, workspace, plan])
    session.commit()
    return task


def create_ready_source(session, task: ResearchTask, parsed_path: str | None = None, *, status: SourceStatus = SourceStatus.READY) -> Source:
    source = Source(
        workspace=task.workspace,
        task=task,
        source_type="file",
        source_name="行业白皮书",
        publisher="用户资料库",
        license_status="user_uploaded",
        access_method="upload",
        tier="tier_1",
        status=status,
        source_metadata={"parsed_path": parsed_path, "parser": "plain_text"} if parsed_path else {"parser": "plain_text"},
        created_by="user-1",
    )
    session.add(source)
    session.commit()
    return source


def test_extract_evidence_creates_pool_artifact_log_and_lists_results(session, tmp_path):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    parsed_path = tmp_path / "parsed.md"
    parsed_path.write_text(
        "\n".join(
            [
                "2024 年中国新能源汽车市场规模达到 1.2 万亿元，同比增长 18%。",
                "头部企业 CR3 份额达到 62%，竞争格局继续集中。",
                "| 指标 | 2024 年数值 |",
                "| 市场规模 | 1.2 万亿元 |",
            ]
        ),
        encoding="utf-8",
    )
    source = create_ready_source(session, task, str(parsed_path))

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/evidence/extract",
        json={"created_by": "analyst-1"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["task_id"] == str(task.task_id)
    assert body["created_count"] >= 3
    assert body["evidence_count"] == body["created_count"]
    assert body["sources_scanned"] == 1
    assert body["sources_without_text"] == 0
    assert {item["subject"] for item in body["evidence"]} >= {"市场规模", "竞争格局"}
    assert any(item["evidence_type"] == "table_row" for item in body["evidence"])
    competition_evidence = next(item for item in body["evidence"] if item["subject"] == "竞争格局")
    assert competition_evidence["value_text"] == "62%"
    assert competition_evidence["numeric_value"] == 62
    assert all(item["metadata"]["extractor_version"] == "rule_based_v1" for item in body["evidence"])

    session.refresh(task.workspace)
    assert task.workspace.evidence_pool_status == WorkspacePoolStatus.ACTIVE
    assert task.workspace.pool_statuses["evidence"] == WorkspacePoolStatus.ACTIVE.value

    artifact = session.scalars(
        select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "evidence_snapshot")
    ).one()
    assert artifact.artifact_metadata["created_by"] == "analyst-1"
    assert artifact.artifact_metadata["created_count"] == body["created_count"]

    log = session.scalars(select(OperationLog).where(OperationLog.task_id == task.task_id, OperationLog.action == "evidence_extracted")).one()
    assert log.details["source_ids"] == [str(source.source_id)]
    assert log.details["created_count"] == body["created_count"]

    list_response = client.get(f"/api/v1/research-tasks/{task.task_id}/evidence")
    assert list_response.status_code == 200
    assert len(list_response.json()) == body["evidence_count"]

    source_response = client.get(f"/api/v1/research-tasks/{task.task_id}/sources/{source.source_id}/evidence")
    assert source_response.status_code == 200
    assert len(source_response.json()) == body["evidence_count"]
    app.dependency_overrides.clear()


def test_extract_evidence_is_idempotent_and_force_replaces_existing_rows(session, tmp_path):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    parsed_path = tmp_path / "parsed.md"
    parsed_path.write_text("2024 年中国新能源汽车销量达到 950 万辆，同比增长 35%。", encoding="utf-8")
    create_ready_source(session, task, str(parsed_path))

    first = client.post(f"/api/v1/research-tasks/{task.task_id}/evidence/extract", json={"created_by": "analyst-1"})
    second = client.post(f"/api/v1/research-tasks/{task.task_id}/evidence/extract", json={"created_by": "analyst-1"})
    forced = client.post(f"/api/v1/research-tasks/{task.task_id}/evidence/extract", json={"created_by": "analyst-1", "force": True})

    assert first.status_code == 201
    assert second.status_code == 201
    assert forced.status_code == 201
    assert first.json()["created_count"] == 1
    assert second.json()["created_count"] == 0
    assert second.json()["skipped_count"] == 1
    assert forced.json()["created_count"] == 1
    assert forced.json()["evidence_count"] == 1
    assert len(session.scalars(select(Evidence).where(Evidence.task_id == task.task_id)).all()) == 1
    app.dependency_overrides.clear()


def test_extract_evidence_can_read_parsed_document_artifact_fallback(session, tmp_path):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    source = create_ready_source(session, task)
    parsed_path = tmp_path / "artifact-parsed.md"
    parsed_path.write_text("全国充电基础设施保有量在 2024 年达到 860 万台。", encoding="utf-8")
    session.add(
        WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type="parsed_document",
            owner_agent_id="DeepScout",
            status="ready",
            artifact_metadata={"source_id": str(source.source_id), "path": str(parsed_path)},
        )
    )
    session.commit()

    response = client.post(f"/api/v1/research-tasks/{task.task_id}/evidence/extract", json={"source_ids": [str(source.source_id)]})

    assert response.status_code == 201
    assert response.json()["created_count"] == 1
    assert response.json()["evidence"][0]["subject"] == "基础设施"
    app.dependency_overrides.clear()


def test_extract_evidence_returns_409_when_no_ready_sources(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)

    response = client.post(f"/api/v1/research-tasks/{task.task_id}/evidence/extract", json={})

    assert response.status_code == 409
    assert "暂无可抽取证据" in response.json()["detail"]
    app.dependency_overrides.clear()


def test_evidence_endpoints_return_404_for_missing_task_or_source(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    missing_id = UUID("550e8400-e29b-41d4-a716-446655440000")

    missing_task_response = client.get(f"/api/v1/research-tasks/{missing_id}/evidence")
    missing_source_response = client.get(f"/api/v1/research-tasks/{task.task_id}/sources/{missing_id}/evidence")

    assert missing_task_response.status_code == 404
    assert missing_task_response.json()["detail"] == "未找到研究任务。"
    assert missing_source_response.status_code == 404
    assert missing_source_response.json()["detail"] == "来源不存在。"
    app.dependency_overrides.clear()
