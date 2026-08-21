from __future__ import annotations

from unittest.mock import Mock
from uuid import uuid4

from app.workers.task_runner import CeleryTaskRunner


def test_celery_task_runner_enqueues_task_without_waiting():
    async_result = Mock(id="job-123")
    celery_task = Mock(delay=Mock(return_value=async_result))
    runner = CeleryTaskRunner(task_registry={"chief_architect.generate": celery_task})

    task_id = uuid4()
    result = runner.run("chief_architect.generate", {"task_id": str(task_id)})

    celery_task.delay.assert_called_once_with({"task_id": str(task_id)})
    assert result == {"job_id": "job-123", "status": "queued"}
