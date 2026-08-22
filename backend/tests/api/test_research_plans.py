from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db
from app.agents.router import AgentRouter
from app.main import app
from app.models.enums import TaskStatus, WorkspaceInitStatus
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace

client = TestClient(app)


def get_test_db(session):
    def _get_db():
        yield session

    return _get_db


def create_task(client_instance: TestClient, payload: dict) -> str:
    response = client_instance.post("/api/v1/research-tasks", json=payload)
    assert response.status_code == 201
    return response.json()["task_id"]


def test_generate_plan_returns_minimal_fields(session, monkeypatch):
    def fake_run(self, agent_id: str, context: dict):
        return type(
            "AgentRunResult",
            (),
            {
                "agent_id": "ChiefArchitect",
                "model_name": "deepseek-v4-pro",
                "task_id": context["task_id"],
                "status": "succeeded",
                "output": {
                    "hypotheses": [{"id": index, "statement": f"假设 {index}"} for index in range(1, 6)],
                    "outline": {"sections": ["行业概览"]},
                    "agent_split": {"ChiefArchitect": "规划"},
                    "stage_plan": [{"phase": "P1", "label": "来源采集"}],
                    "handoff_to": "HumanReviewer",
                },
                "failure_reason": None,
            },
        )()

    monkeypatch.setattr(AgentRouter, "run", fake_run)
    app.dependency_overrides[get_db] = get_test_db(session)
    task_id = create_task(
        client,
        {
            "industry_name": "新能源",
            "region": "中国",
            "time_range": "2024-2025",
            "research_goal": "评估行业机会",
            "target_audience": "投资团队",
            "exclusion_scope": "不包含海外市场",
            "created_by": "user-1",
        },
    )

    response = client.post(f"/api/v1/research-tasks/{task_id}/plans")

    assert response.status_code == 201
    body = response.json()
    assert UUID(body["plan_id"])
    assert body["task_id"] == task_id
    assert body["status"] == "waiting_confirmation"
    assert body["handoff_to"] == "HumanReviewer"
    app.dependency_overrides.clear()


def test_generate_plan_blocks_when_workspace_is_not_ready(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = ResearchTask(
        industry_name="新能源",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业机会",
        target_audience="投资团队",
        exclusion_scope="不包含海外市场",
        created_by="user-1",
        status=TaskStatus.CREATED,
    )
    workspace = SharedWorkspace(task=task, init_status=WorkspaceInitStatus.PENDING)
    session.add(task)
    session.add(workspace)
    session.commit()

    response = client.post(f"/api/v1/research-tasks/{task.task_id}/plans")

    assert response.status_code == 409
    assert response.json()["detail"] == "Shared Workspace is not ready"
    app.dependency_overrides.clear()
