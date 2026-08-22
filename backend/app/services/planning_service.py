from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.router import AgentRouter
from app.core.config import settings
from app.models.enums import ConfirmationAction, PlanStatus, TaskStatus, WorkspaceInitStatus
from app.models.plan_confirmation import PlanConfirmation
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.repositories.research_task_repository import ResearchTaskRepository
from app.workers.task_runner import CeleryTaskRunner, SyncTaskRunner, TaskRunner


@dataclass
class ChiefArchitectResult:
    plan_id: UUID
    task_id: UUID
    status: PlanStatus
    handoff_to: str | None
    hypotheses: list[dict]
    outline: dict
    agent_split: dict
    stage_plan: list[dict]


class WorkspaceNotReadyError(RuntimeError):
    pass


class ChiefArchitect:
    def __init__(self, router: AgentRouter | None = None) -> None:
        self.router = router or AgentRouter.from_settings()

    def generate(self, task: ResearchTask) -> ChiefArchitectResult:
        result = self.router.run("ChiefArchitect", _task_context(task))
        output = result.output
        return ChiefArchitectResult(
            plan_id=task.task_id,
            task_id=result.task_id,
            status=PlanStatus.WAITING_CONFIRMATION,
            handoff_to=result.handoff_to,
            hypotheses=output.get("hypotheses", []),
            outline=output.get("outline", {}),
            agent_split=output.get("agent_split", {}),
            stage_plan=output.get("stage_plan", []),
        )


def _task_context(task: ResearchTask) -> dict:
    return {
        "task_id": str(task.task_id),
        "industry_name": task.industry_name,
        "region": task.region,
        "time_range": task.time_range,
        "research_goal": task.research_goal,
        "target_audience": task.target_audience,
        "exclusion_scope": task.exclusion_scope,
    }


class PlanningService:
    default_task_runner: TaskRunner | None = None

    def __init__(self, session: Session, task_runner: TaskRunner | None = None) -> None:
        self.session = session
        self.task_runner = task_runner or self._resolve_task_runner()
        self.task_repository = ResearchTaskRepository(session)
        self._agent_router: AgentRouter | None = None

    @property
    def agent_router(self) -> AgentRouter:
        if self._agent_router is None:
            self._agent_router = AgentRouter.from_settings()
        return self._agent_router

    def _resolve_task_runner(self) -> TaskRunner:
        if self.default_task_runner is not None:
            return self.default_task_runner
        if settings.task_runner.lower() == "celery":
            from app.workers.planning_tasks import TASK_REGISTRY

            return CeleryTaskRunner(task_registry=TASK_REGISTRY)
        return SyncTaskRunner()

    def generate_plan(self, task_id: UUID) -> ResearchPlan | dict | None:
        task = self.task_repository.get(task_id)
        if task is None:
            return None

        self._ensure_workspace_ready(task)
        queued = self.task_runner.run("chief_architect.generate", {"task_id": str(task_id)})
        if queued.get("status") == "queued":
            return queued

        result = self.agent_router.run("ChiefArchitect", _task_context(task))
        output = result.output
        plan = ResearchPlan(
            task=task,
            hypotheses=output.get("hypotheses", []),
            outline=output.get("outline", {}),
            agent_split=output.get("agent_split", {}),
            stage_plan=output.get("stage_plan", []),
            handoff_to=output.get("handoff_to", "HumanReviewer"),
            status=PlanStatus.WAITING_CONFIRMATION,
        )
        self.session.add(plan)
        task.status = TaskStatus.WAITING_CONFIRMATION
        self.session.commit()
        self.session.refresh(plan)
        return plan

    def _ensure_workspace_ready(self, task: ResearchTask) -> None:
        if task.workspace is None:
            raise WorkspaceNotReadyError("Shared Workspace is not initialized")
        if task.workspace.init_status != WorkspaceInitStatus.READY:
            raise WorkspaceNotReadyError("Shared Workspace is not ready")

    def get_plan(self, plan_id: UUID) -> ResearchPlan | None:
        return self.session.get(ResearchPlan, plan_id)

    def get_latest_plan_for_task(self, task_id: UUID) -> ResearchPlan | None:
        statement = (
            select(ResearchPlan)
            .where(ResearchPlan.task_id == task_id)
            .order_by(ResearchPlan.created_at.desc(), ResearchPlan.plan_id.desc())
        )
        return self.session.scalars(statement).first()

    def confirm_plan(self, plan_id: UUID, action: ConfirmationAction, comment: str | None, confirmed_by: str) -> dict:
        plan = self.session.get(ResearchPlan, plan_id)
        if plan is None:
            return {"status_code": 404}

        task = plan.task
        confirmation = PlanConfirmation(task=task, plan=plan, action=action, comment=comment, confirmed_by=confirmed_by)
        self.session.add(confirmation)

        if action is ConfirmationAction.CONFIRM:
            plan.status = PlanStatus.CONFIRMED
            task.status = TaskStatus.READY_FOR_INGESTION
            next_status = TaskStatus.READY_FOR_INGESTION.value
        elif action is ConfirmationAction.MODIFY:
            plan.status = PlanStatus.MODIFIED
            task.status = TaskStatus.WAITING_CONFIRMATION
            next_status = TaskStatus.WAITING_CONFIRMATION.value
        else:
            plan.status = PlanStatus.TERMINATED
            task.status = TaskStatus.CANCELLED
            next_status = TaskStatus.CANCELLED.value

        self.session.commit()
        self.session.refresh(plan)
        return {
            "confirmation_id": confirmation.confirmation_id,
            "plan_id": plan.plan_id,
            "task_id": task.task_id,
            "action": action.value,
            "comment": comment,
            "confirmed_by": confirmed_by,
            "next_status": next_status,
        }

    def terminate_task(self, task_id: UUID, reason: str) -> ResearchTask | None:
        task = self.task_repository.get(task_id)
        if task is None:
            return None
        task.status = TaskStatus.CANCELLED
        self.session.commit()
        self.session.refresh(task)
        return task
