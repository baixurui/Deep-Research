from __future__ import annotations

from enum import Enum
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent_run import AgentRun
from app.models.enums import AgentRunStatus
from app.models.research_task import ResearchTask

MAX_SUMMARY_DEPTH = 4
MAX_SUMMARY_ITEMS = 30
MAX_SUMMARY_STRING_LENGTH = 500
SENSITIVE_KEY_PARTS = ("authorization", "bearer", "credential", "key", "password", "secret", "token")


class AgentRunError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class AgentRunService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_runs(self, task_id: UUID) -> list[AgentRun]:
        if self.session.get(ResearchTask, task_id) is None:
            raise AgentRunError("Research task not found", status_code=404)
        statement = select(AgentRun).where(AgentRun.task_id == task_id).order_by(AgentRun.created_at, AgentRun.run_id)
        return list(self.session.scalars(statement).all())

    def record(
        self,
        *,
        task: ResearchTask,
        agent_id: str,
        input_summary: dict | None = None,
        output_summary: dict | None = None,
        status: AgentRunStatus | str = AgentRunStatus.SUCCEEDED,
        failure_reason: str | None = None,
        handoff_to: str | None = None,
    ) -> AgentRun:
        run = AgentRun(
            task=task,
            agent_id=agent_id,
            input_summary=safe_summary(input_summary or {}),
            output_summary=safe_summary(output_summary or {}),
            status=coerce_agent_run_status(status),
            failure_reason=truncate_string(failure_reason) if failure_reason else None,
            handoff_to=handoff_to,
        )
        self.session.add(run)
        self.session.flush()
        return run


def coerce_agent_run_status(status: AgentRunStatus | str) -> AgentRunStatus:
    if isinstance(status, AgentRunStatus):
        return status
    normalized = str(status).strip().lower()
    aliases = {
        "success": AgentRunStatus.SUCCEEDED,
        "successful": AgentRunStatus.SUCCEEDED,
        "completed": AgentRunStatus.SUCCEEDED,
        "complete": AgentRunStatus.SUCCEEDED,
        "error": AgentRunStatus.FAILED,
        "failure": AgentRunStatus.FAILED,
    }
    if normalized in aliases:
        return aliases[normalized]
    try:
        return AgentRunStatus(normalized)
    except ValueError:
        return AgentRunStatus.FAILED


def safe_summary(value, *, depth: int = 0):
    if depth >= MAX_SUMMARY_DEPTH:
        return summarize_leaf(value)
    if isinstance(value, dict):
        result = {}
        for index, (key, item) in enumerate(value.items()):
            if index >= MAX_SUMMARY_ITEMS:
                result["truncated_items"] = len(value) - MAX_SUMMARY_ITEMS
                break
            key_text = str(key)
            if is_sensitive_key(key_text):
                result[key_text] = "[redacted]"
                continue
            result[key_text] = safe_summary(item, depth=depth + 1)
        return result
    if isinstance(value, (list, tuple, set)):
        items = list(value)
        result = [safe_summary(item, depth=depth + 1) for item in items[:MAX_SUMMARY_ITEMS]]
        if len(items) > MAX_SUMMARY_ITEMS:
            result.append({"truncated_items": len(items) - MAX_SUMMARY_ITEMS})
        return result
    return summarize_leaf(value)


def summarize_leaf(value):
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, str):
        return truncate_string(value)
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return truncate_string(str(value))


def truncate_string(value: str) -> str:
    if len(value) <= MAX_SUMMARY_STRING_LENGTH:
        return value
    return f"{value[:MAX_SUMMARY_STRING_LENGTH]}..."


def is_sensitive_key(key: str) -> bool:
    normalized = key.lower()
    return any(part in normalized for part in SENSITIVE_KEY_PARTS)
