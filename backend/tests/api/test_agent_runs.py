from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db
from app.agents.router import AgentRouter
from app.main import app


def get_test_db(session):
    def _get_db():
        yield session

    return _get_db


def create_task(client_instance: TestClient) -> str:
    response = client_instance.post(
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
    assert response.status_code == 201
    return response.json()["task_id"]


def test_list_agent_runs_returns_chief_architect_record_after_plan_generation(session, monkeypatch):
    def fake_run(self, agent_id: str, context: dict):
        return type(
            "AgentRunResult",
            (),
            {
                "agent_id": agent_id,
                "model_name": "deepseek-v4-pro",
                "task_id": context["task_id"],
                "status": "succeeded",
                "output": {
                    "hypotheses": [{"id": index, "statement": f"假设 {index}"} for index in range(1, 6)],
                    "outline": {"sections": ["行业概览", "竞争格局"]},
                    "agent_split": {"ChiefArchitect": "规划"},
                    "stage_plan": [{"phase": "P1", "label": "来源采集"}],
                    "handoff_to": "HumanReviewer",
                },
                "failure_reason": None,
            },
        )()

    monkeypatch.setattr(AgentRouter, "run", fake_run)
    app.dependency_overrides[get_db] = get_test_db(session)
    client = TestClient(app)
    task_id = create_task(client)

    plan_response = client.post(f"/api/v1/research-tasks/{task_id}/plans")
    assert plan_response.status_code == 201

    response = client.get(f"/api/v1/research-tasks/{task_id}/agent-runs")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    run = body[0]
    assert run["task_id"] == task_id
    assert run["agent_id"] == "ChiefArchitect"
    assert run["status"] == "succeeded"
    assert run["input_summary"]["industry_name"] == "新能源"
    assert run["output_summary"]["model_name"] == "deepseek-v4-pro"
    assert run["output_summary"]["hypotheses_count"] == 5
    assert run["output_summary"]["outline_section_count"] == 2
    assert run["handoff_to"] == "HumanReviewer"
    app.dependency_overrides.clear()


def test_list_agent_runs_returns_404_for_missing_task(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    client = TestClient(app)

    response = client.get("/api/v1/research-tasks/550e8400-e29b-41d4-a716-446655440000/agent-runs")

    assert response.status_code == 404
    assert response.json()["detail"] == "Research task not found"
    app.dependency_overrides.clear()
