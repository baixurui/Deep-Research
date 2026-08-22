from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.research_task import ResearchTask
from app.models.shared_workspace import SharedWorkspace

from .base import BaseRepository


class ResearchTaskRepository(BaseRepository):
    def create_with_workspace(self, task: ResearchTask, workspace: SharedWorkspace) -> ResearchTask:
        self.session.add(task)
        self.session.add(workspace)
        self.session.commit()
        self.session.refresh(task)
        self.session.refresh(workspace)
        return task

    def get(self, task_id: UUID) -> ResearchTask | None:
        return self.session.get(ResearchTask, task_id)

    def list(self) -> list[ResearchTask]:
        statement = select(ResearchTask).order_by(desc(ResearchTask.created_at))
        return list(self.session.scalars(statement).all())
