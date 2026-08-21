from uuid import UUID

from sqlalchemy.orm import Session

from app.models.shared_workspace import SharedWorkspace

from .base import BaseRepository


class WorkspaceRepository(BaseRepository):
    def get(self, workspace_id: UUID) -> SharedWorkspace | None:
        return self.session.get(SharedWorkspace, workspace_id)
