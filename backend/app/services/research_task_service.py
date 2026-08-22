from uuid import UUID

from sqlalchemy.orm import Session

from app.models.enums import TaskStatus, WorkspaceInitStatus
from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace
from app.repositories.research_task_repository import ResearchTaskRepository


class ResearchTaskService:
    def __init__(self, session: Session) -> None:
        self.repository = ResearchTaskRepository(session)

    def create_task(self, **task_data) -> ResearchTask:
        task = ResearchTask(**task_data, status=TaskStatus.PLANNING)
        workspace = SharedWorkspace(task=task, init_status=WorkspaceInitStatus.READY)
        return self.repository.create_with_workspace(task, workspace)

    def get_task(self, task_id: UUID) -> ResearchTask | None:
        return self.repository.get(task_id)

    def list_tasks(self) -> list[ResearchTask]:
        return self.repository.list()
