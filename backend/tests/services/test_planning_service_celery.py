from unittest.mock import Mock
from uuid import uuid4

from app.models.enums import WorkspaceInitStatus
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.services.planning_service import PlanningService
from app.workers.task_runner import CeleryTaskRunner


def test_celery_mode_does_not_create_agent_router_before_enqueue(monkeypatch):
    class BrokenAgentRouter:
        @classmethod
        def from_settings(cls):
            raise AssertionError("AgentRouter should be lazy in celery enqueue mode")

    task = ResearchTask(
        task_id=uuid4(),
        industry_name="新能源",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业机会",
        target_audience="投资团队",
        exclusion_scope="不包含海外市场",
        created_by="user-1",
    )
    SharedWorkspace(task=task, init_status=WorkspaceInitStatus.READY)
    session = Mock()
    repository = Mock(get=Mock(return_value=task))
    runner = CeleryTaskRunner(task_registry={"chief_architect.generate": Mock(delay=Mock(return_value=Mock(id="job-123")))})
    monkeypatch.setattr("app.services.planning_service.AgentRouter", BrokenAgentRouter)
    service = PlanningService(session, task_runner=runner)
    service.task_repository = repository

    assert service.generate_plan(task.task_id) == {"job_id": "job-123", "status": "queued"}
