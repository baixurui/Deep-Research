import pytest

from app.agents.router import AgentRouter, UnknownAgentError


class FakeBailianClient:
    def chat_completion(self, *, model: str, messages: list[dict[str, str]], temperature: float | None = None):
        raise AssertionError("unknown agent should not call model")


def test_router_rejects_unknown_agent_with_domain_error():
    router = AgentRouter(client=FakeBailianClient())

    with pytest.raises(UnknownAgentError, match="UnknownAgent"):
        router.run("UnknownAgent", {"task_id": "550e8400-e29b-41d4-a716-446655440000"})
