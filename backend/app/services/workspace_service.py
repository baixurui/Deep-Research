from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.workspace_repository import WorkspaceRepository


class WorkspaceService:
    def __init__(self, session: Session) -> None:
        self.repository = WorkspaceRepository(session)

    def get_workspace(self, workspace_id: UUID):
        return self.repository.get(workspace_id)
