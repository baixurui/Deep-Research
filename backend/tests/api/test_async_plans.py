from __future__ import annotations

from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db
from app.main import app
from app.services.planning_service import PlanningService
from app.workers.task_runner import CeleryTaskRunner


def test_generate_plan_in_celery_mode_returns_accepted_job(session, monkeypatch):
    async_result = Mock(id="job-123")
    celery_task = Mock(delay=Mock(return_value=async_result))
    runner = CeleryTaskRunner(task_registry={"chief_architect.generate": celery_task})
    monkeypatch.setattr(PlanningService, "default_task_runner", runner, raising=False)
    app.dependency_overrides[get_db] = lambda: (yield session)

    client = TestClient(app)
    task_response = client.post(
        "/api/v1/research-tasks",
        json={
            "industry_name": "新能源",
            "region": "中国",
            "time_range": "2024-2025",
            "research_goal": "评估行业机会",
            "target_audience": "投资团队",
            "exclusion_scope": "不包含海外市场",
            "created_by": "user-1",
        },
    )

    assert task_response.status_code == 201
    task_id = task_response.json()["task_id"]
    plan_response = client.post(f"/api/v1/research-tasks/{task_id}/plans")

    assert plan_response.status_code == 202
    assert plan_response.json() == {"job_id": "job-123", "status": "queued"}
    celery_task.delay.assert_called_once_with({"task_id": task_id})
    app.dependency_overrides.clear()
