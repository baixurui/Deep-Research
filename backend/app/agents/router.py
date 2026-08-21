from __future__ import annotations

from uuid import UUID

from app.agents.contracts import AgentRunResult
from app.agents.definitions import build_agent_definitions
from app.agents.prompts import build_messages
from app.core.config import settings
from app.llm.bailian_client import BailianClient


class UnknownAgentError(ValueError):
    pass


class AgentRouter:
    def __init__(self, client: BailianClient, definitions: dict | None = None) -> None:
        self.client = client
        self.definitions = definitions or build_agent_definitions(
            qwen_model=settings.bailian_qwen_model,
            deepseek_model=settings.bailian_deepseek_model,
        )

    @classmethod
    def from_settings(cls) -> AgentRouter:
        return cls(
            BailianClient(
                api_key=settings.bailian_api_key,
                base_url=settings.bailian_base_url,
            )
        )

    def run(self, agent_id: str, context: dict) -> AgentRunResult:
        definition = self.definitions.get(agent_id)
        if definition is None:
            raise UnknownAgentError(f"Unknown agent_id: {agent_id}")
        response = self.client.chat_completion(
            model=definition.model_name,
            messages=build_messages(agent_id, context, definitions=self.definitions),
        )
        return AgentRunResult(
            agent_id=agent_id,
            model_name=definition.model_name,
            task_id=UUID(context["task_id"]),
            status="succeeded",
            output=response.parsed,
            handoff_to=None,
            failure_reason=None,
        )
