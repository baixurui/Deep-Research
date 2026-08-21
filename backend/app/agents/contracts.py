from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


@dataclass(slots=True)
class AgentRunResult:
    agent_id: str
    model_name: str
    task_id: UUID
    status: str
    output: dict
    handoff_to: str | None = None
    failure_reason: str | None = None


@dataclass(slots=True)
class ChiefArchitectResult:
    agent_id: str
    model_name: str
    task_id: UUID
    status: str
    output: dict
    handoff_to: str | None = None
    failure_reason: str | None = None
