from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.schemas.research_task import ResearchTaskCreate, ResearchTaskDeleteResult, ResearchTaskListItem, ResearchTaskRead
from app.schemas.shared_workspace import SharedWorkspaceRead
from app.services.research_task_service import ResearchTaskService
from app.services.workspace_service import WorkspaceService

router = APIRouter()


@router.post("/research-tasks", response_model=ResearchTaskRead, status_code=status.HTTP_201_CREATED)
def create_research_task(payload: ResearchTaskCreate, db: Session = Depends(get_db)) -> ResearchTaskRead:
    task = ResearchTaskService(db).create_task(**payload.model_dump())
    return ResearchTaskRead.model_validate({
        **payload.model_dump(),
        "task_id": task.task_id,
        "workspace_id": task.workspace.workspace_id if task.workspace else None,
        "status": task.status,
    })


@router.get("/research-tasks", response_model=list[ResearchTaskListItem])
def list_research_tasks(db: Session = Depends(get_db)) -> list[ResearchTaskListItem]:
    return [ResearchTaskListItem.model_validate(item) for item in ResearchTaskService(db).list_task_summaries()]


@router.get("/research-tasks/{task_id}", response_model=ResearchTaskRead)
def get_research_task(task_id: UUID, db: Session = Depends(get_db)) -> ResearchTaskRead:
    task = ResearchTaskService(db).get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Research task not found")
    return ResearchTaskRead.model_validate({
        "task_id": task.task_id,
        "workspace_id": task.workspace.workspace_id if task.workspace else None,
        "industry_name": task.industry_name,
        "region": task.region,
        "time_range": task.time_range,
        "research_goal": task.research_goal,
        "target_audience": task.target_audience,
        "exclusion_scope": task.exclusion_scope,
        "report_template": task.report_template,
        "created_by": task.created_by,
        "status": task.status,
    })


@router.delete("/research-tasks/{task_id}", response_model=ResearchTaskDeleteResult)
def delete_research_task(task_id: UUID, db: Session = Depends(get_db)) -> ResearchTaskDeleteResult:
    result = ResearchTaskService(db).delete_task(task_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Research task not found")
    return ResearchTaskDeleteResult.model_validate(result)


@router.get("/shared-workspaces/{workspace_id}", response_model=SharedWorkspaceRead)
def get_shared_workspace(workspace_id: UUID, db: Session = Depends(get_db)) -> SharedWorkspaceRead:
    workspace = WorkspaceService(db).get_workspace(workspace_id)
    if workspace is None:
        raise HTTPException(status_code=404, detail="Shared workspace not found")
    return SharedWorkspaceRead.model_validate(workspace)
