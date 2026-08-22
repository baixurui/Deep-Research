from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db
from app.main import app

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
    assert body[0]["status"] == "planning"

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
