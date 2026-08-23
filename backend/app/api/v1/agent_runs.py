from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.schemas.agent_run import AgentRunRead
from app.services.agent_run_service import AgentRunError, AgentRunService

router = APIRouter()


@router.get("/research-tasks/{task_id}/agent-runs", response_model=list[AgentRunRead])
def list_agent_runs(task_id: UUID, db: Session = Depends(get_db)) -> list[AgentRunRead]:
    try:
        runs = AgentRunService(db).list_runs(task_id)
    except AgentRunError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    return [AgentRunRead.model_validate(run) for run in runs]
