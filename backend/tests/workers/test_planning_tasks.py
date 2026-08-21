from __future__ import annotations

from unittest.mock import Mock
from uuid import uuid4

from app.workers import planning_tasks
from app.workers.task_runner import SyncTaskRunner


def test_celery_worker_executes_planning_synchronously(monkeypatch):
    session = Mock()
    monkeypatch.setattr(planning_tasks, "get_session_local", lambda: lambda: session)
    captured: dict[str, object] = {}

    class FakePlanningService:
        def __init__(self, session_arg, task_runner=None):
            captured["task_runner"] = task_runner

        def generate_plan(self, task_id):
            return Mock(plan_id=uuid4(), task_id=task_id, status=Mock(value="waiting_confirmation"))

    monkeypatch.setattr(planning_tasks, "PlanningService", FakePlanningService)
    task_id = uuid4()

    result = planning_tasks.generate_plan_task.run({"task_id": str(task_id)})

    assert isinstance(captured["task_runner"], SyncTaskRunner)
    assert result["task_id"] == str(task_id)
    session.close.assert_called_once()
