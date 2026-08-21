from __future__ import annotations

import pytest

from app.agents.router import AgentRouter


class FakeBailianClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, list[dict[str, str]]]] = []

    def chat_completion(self, *, model: str, messages: list[dict[str, str]], temperature: float | None = None):
        self.calls.append((model, messages))
        return type("Response", (), {"content": "{}", "parsed": {}, "raw": {}})()


@pytest.mark.parametrize(
    ("agent_id", "expected_model"),
    [
        ("ChiefArchitect", "deepseek-v4-pro"),
        ("DeepScout", "qwen3.7-plus"),
        ("DataAnalyst", "deepseek-v4-pro"),
        ("CodeWizard", "deepseek-v4-pro"),
        ("LeadWriter", "deepseek-v4-pro"),
        ("CriticMaster", "deepseek-v4-pro"),
    ],
)
def test_router_uses_expected_model(agent_id, expected_model):
    fake_bailian_client = FakeBailianClient()
    router = AgentRouter(client=fake_bailian_client)

    result = router.run(agent_id, {"task_id": "550e8400-e29b-41d4-a716-446655440000", "industry_name": "新能源"})

    assert result.model_name == expected_model
    assert result.agent_id == agent_id
    assert fake_bailian_client.calls[0][0] == expected_model
