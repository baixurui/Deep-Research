from __future__ import annotations

from uuid import UUID

from app.db.session import get_session_local
from app.services.planning_service import PlanningService
from app.workers.celery_app import celery_app
from app.workers.task_runner import SyncTaskRunner


@celery_app.task(name="chief_architect.generate")
def generate_plan_task(payload: dict) -> dict:
    session = get_session_local()()
    try:
        plan = PlanningService(session, task_runner=SyncTaskRunner()).generate_plan(UUID(payload["task_id"]))
        if plan is None:
            raise ValueError("Research task not found")
        return {"plan_id": str(plan.plan_id), "task_id": str(plan.task_id), "status": plan.status.value}
    finally:
        session.close()


TASK_REGISTRY = {"chief_architect.generate": generate_plan_task}
