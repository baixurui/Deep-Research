from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db
from app.agents.router import AgentRouter
from app.main import app
from app.models.enums import TaskStatus


@pytest.fixture()
def client_with_session(session):
    def _get_db():
        yield session

    app.dependency_overrides[get_db] = _get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def created_task_id(client_with_session):
    payload = {
        "industry_name": "新能源",
        "region": "中国",
        "time_range": "2024-2025",
        "research_goal": "评估行业机会",
        "target_audience": "投资团队",
        "exclusion_scope": "不包含海外市场",
        "created_by": "user-1",
    }
    response = client_with_session.post("/api/v1/research-tasks", json=payload)
    assert response.status_code == 201
    return response.json()["task_id"]


def test_generate_plan_uses_real_chief_architect_output(client_with_session, created_task_id, monkeypatch):
    def fake_run(self, agent_id: str, context: dict):
        assert agent_id == "ChiefArchitect"
        return type(
            "AgentRunResult",
            (),
            {
                "agent_id": "ChiefArchitect",
                "model_name": "deepseek-v4-pro",
                "task_id": context["task_id"],
                "status": "succeeded",
                "output": {
                    "hypotheses": [
                        {"id": 1, "statement": "假设 1", "validation_path": "来源核验", "failure_signals": ["证据不足"]},
                        {"id": 2, "statement": "假设 2", "validation_path": "来源核验", "failure_signals": ["证据不足"]},
                        {"id": 3, "statement": "假设 3", "validation_path": "来源核验", "failure_signals": ["证据不足"]},
                        {"id": 4, "statement": "假设 4", "validation_path": "来源核验", "failure_signals": ["证据不足"]},
                        {"id": 5, "statement": "假设 5", "validation_path": "来源核验", "failure_signals": ["证据不足"]},
                    ],
                    "outline": {"sections": ["行业概览", "竞争格局"]},
                    "agent_split": {"ChiefArchitect": "规划"},
                    "stage_plan": [{"phase": "P1", "label": "来源采集"}],
                    "handoff_to": "HumanReviewer",
                },
                "failure_reason": None,
            },
        )()

    monkeypatch.setattr(AgentRouter, "run", fake_run)

    response = client_with_session.post(f"/api/v1/research-tasks/{created_task_id}/plans")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "waiting_confirmation"
    assert len(body["hypotheses"]) == 5


def test_get_latest_plan_for_task_returns_generated_plan(client_with_session, created_task_id, monkeypatch):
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

    create_response = client_with_session.post(f"/api/v1/research-tasks/{created_task_id}/plans")
    plan_id = create_response.json()["plan_id"]

    response = client_with_session.get(f"/api/v1/research-tasks/{created_task_id}/plans/latest")

    assert response.status_code == 200
    assert response.json()["plan_id"] == plan_id


def test_confirm_plan_moves_task_to_ready_for_ingestion(client_with_session, created_task_id, monkeypatch):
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

    create_response = client_with_session.post(f"/api/v1/research-tasks/{created_task_id}/plans")
    plan_id = create_response.json()["plan_id"]

    response = client_with_session.post(
        f"/api/v1/research-plans/{plan_id}/confirmations",
        json={"action": "confirm", "comment": "可以进入下一阶段", "confirmed_by": "user-1"},
    )

    assert response.status_code == 201
    assert response.json()["next_status"] == TaskStatus.READY_FOR_INGESTION.value
