from __future__ import annotations

from unittest.mock import Mock

import pytest

from app.workers.task_runner import CeleryTaskRunner, TaskQueueError


def test_celery_task_runner_wraps_enqueue_failure():
    celery_task = Mock()
    celery_task.delay.side_effect = RuntimeError("redis unavailable")
    runner = CeleryTaskRunner(task_registry={"chief_architect.generate": celery_task})

    with pytest.raises(TaskQueueError, match="chief_architect.generate"):
        runner.run("chief_architect.generate", {"task_id": "task-1"})
