from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


class TaskQueueError(RuntimeError):
    pass


class TaskRunner(Protocol):
    def run(self, task_name: str, payload: dict) -> dict:
        ...


@dataclass
class SyncTaskRunner:
    def run(self, task_name: str, payload: dict) -> dict:
        return payload


@dataclass
class CeleryTaskRunner:
    task_registry: dict[str, object] = field(default_factory=dict)

    def run(self, task_name: str, payload: dict) -> dict:
        task = self.task_registry[task_name]
        try:
            async_result = task.delay(payload)
        except Exception as error:
            raise TaskQueueError(f"Failed to enqueue task {task_name}") from error
        return {"job_id": async_result.id, "status": "queued"}
