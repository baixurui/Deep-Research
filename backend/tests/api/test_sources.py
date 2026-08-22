from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.enums import PlanStatus, TaskStatus, WorkspaceInitStatus
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.services import source_ingestion_service
from app.services.source_ingestion_service import FetchedDocument

client = TestClient(app)


def get_test_db(session):
    def _get_db():
        yield session

    return _get_db


def create_confirmed_task(session) -> ResearchTask:
    task = ResearchTask(
        industry_name="新能源",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业机会",
        target_audience="投资团队",
        exclusion_scope="不包含海外市场",
        created_by="user-1",
        status=TaskStatus.READY_FOR_INGESTION,
    )
    workspace = SharedWorkspace(task=task, init_status=WorkspaceInitStatus.READY)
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


def test_source_policy_returns_limits_and_whitelist(session):
    app.dependency_overrides[get_db] = get_test_db(session)

    response = client.get("/api/v1/source-policies")

    assert response.status_code == 200
    body = response.json()
    assert "pdf" in body["supported_file_types"]
    assert body["max_file_size_mb"] == 50
    assert any(item["key"] == "stats" for item in body["whitelist_sources"])
    app.dependency_overrides.clear()


def test_ingest_url_source_creates_source_artifacts_and_updates_workspace(session, monkeypatch, tmp_path):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)

    def fake_fetch_url(url: str) -> FetchedDocument:
        return FetchedDocument(
            final_url=url,
            content=b"<html><body><h1>Market report</h1><p>Sales grew in 2024.</p></body></html>",
            content_type="text/html; charset=utf-8",
            status_code=200,
        )

    monkeypatch.setattr(source_ingestion_service, "fetch_url", fake_fetch_url)
    monkeypatch.setattr(source_ingestion_service, "resolve_storage_root", lambda: tmp_path)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/url",
        json={"source_url": "https://www.stats.gov.cn/report.html", "source_type": "whitelist", "created_by": "user-1"},
    )

    assert response.status_code == 201
    body = response.json()
    assert UUID(body["source"]["source_id"])
    assert body["source"]["status"] == "ready"
    assert body["source"]["tier"] == "tier_1"
    assert body["source"]["publisher"] == "国家统计局"
    assert len(body["artifact_ids"]) == 2

    workspace_response = client.get(f"/api/v1/shared-workspaces/{task.workspace.workspace_id}")
    assert workspace_response.json()["source_pool_status"] == "active"
    app.dependency_overrides.clear()


def test_restricted_url_is_recorded_as_blocked_source(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/url",
        json={"source_url": "https://example.com/login?next=report", "source_type": "url", "created_by": "user-1"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["source"]["status"] == "blocked"
    assert "登录" in body["source"]["failure_reason"]
    assert body["artifact_ids"] == []
    app.dependency_overrides.clear()


def test_upload_authorized_text_file_creates_source_and_deduplicates(session, monkeypatch, tmp_path):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_ingestion_service, "resolve_storage_root", lambda: tmp_path)

    upload = {
        "file": ("market.md", b"# Market\nAuthorized user material.", "text/markdown"),
    }
    form = {
        "source_name": "用户上传资料",
        "created_by": "user-1",
        "authorization_confirmed": "true",
    }

    response = client.post(f"/api/v1/research-tasks/{task.task_id}/sources/files", files=upload, data=form)
    duplicate_response = client.post(f"/api/v1/research-tasks/{task.task_id}/sources/files", files=upload, data=form)

    assert response.status_code == 201
    assert response.json()["source"]["status"] == "ready"
    assert response.json()["source"]["metadata"]["parser"] == "plain_text"
    assert duplicate_response.status_code == 201
    assert duplicate_response.json()["duplicate_of_source_id"] == response.json()["source"]["source_id"]
    app.dependency_overrides.clear()


def test_upload_rejects_unsupported_file_type(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/files",
        files={"file": ("malware.exe", b"nope", "application/octet-stream")},
        data={"authorization_confirmed": "true"},
    )

    assert response.status_code == 415
    app.dependency_overrides.clear()


def test_source_ingestion_requires_confirmed_plan(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = ResearchTask(
        industry_name="新能源",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业机会",
        target_audience="投资团队",
        exclusion_scope="不包含海外市场",
        created_by="user-1",
        status=TaskStatus.WAITING_CONFIRMATION,
    )
    workspace = SharedWorkspace(task=task, init_status=WorkspaceInitStatus.READY)
    session.add_all([task, workspace])
    session.commit()

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/url",
        json={"source_url": "https://example.com/report", "source_type": "url"},
    )

    assert response.status_code == 409
    assert "尚未确认" in response.json()["detail"]
    app.dependency_overrides.clear()
