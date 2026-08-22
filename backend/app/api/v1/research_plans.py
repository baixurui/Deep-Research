from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.models.enums import ConfirmationAction
from app.schemas.research_plan import (
    PlanConfirmationRead,
    PlanConfirmationRequest,
    ResearchPlanRead,
)
from app.services.planning_service import PlanningService, WorkspaceNotReadyError

router = APIRouter()


@router.post("/research-tasks/{task_id}/plans", response_model=ResearchPlanRead, status_code=status.HTTP_201_CREATED)
def generate_plan(task_id: UUID, db: Session = Depends(get_db)) -> ResearchPlanRead | JSONResponse:
    try:
        plan = PlanningService(db).generate_plan(task_id)
    except WorkspaceNotReadyError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error
    if plan is None:
        raise HTTPException(status_code=404, detail="Research task not found")
    if isinstance(plan, dict):
        return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=plan)
    return ResearchPlanRead.model_validate(plan)


@router.get("/research-plans/{plan_id}", response_model=ResearchPlanRead)
def get_plan(plan_id: UUID, db: Session = Depends(get_db)) -> ResearchPlanRead:
    plan = PlanningService(db).get_plan(plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Research plan not found")
    return ResearchPlanRead.model_validate(plan)


@router.get("/research-tasks/{task_id}/plans/latest", response_model=ResearchPlanRead)
def get_latest_plan_for_task(task_id: UUID, db: Session = Depends(get_db)) -> ResearchPlanRead:
    plan = PlanningService(db).get_latest_plan_for_task(task_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Research plan not found")
    return ResearchPlanRead.model_validate(plan)


@router.post("/research-plans/{plan_id}/confirmations", response_model=PlanConfirmationRead, status_code=status.HTTP_201_CREATED)
def confirm_plan(plan_id: UUID, payload: PlanConfirmationRequest, db: Session = Depends(get_db)) -> PlanConfirmationRead:
    result = PlanningService(db).confirm_plan(
        plan_id=plan_id,
        action=payload.action,
        comment=payload.comment,
        confirmed_by=payload.confirmed_by,
    )
    if result.get("status_code") == 404:
        raise HTTPException(status_code=404, detail="Research plan not found")
    return PlanConfirmationRead.model_validate(result)


@router.post("/research-tasks/{task_id}/terminate")
def terminate_task(task_id: UUID, payload: dict, db: Session = Depends(get_db)) -> dict:
    task = PlanningService(db).terminate_task(task_id, payload.get("reason", ""))
    if task is None:
        raise HTTPException(status_code=404, detail="Research task not found")
    return {"task_id": task.task_id, "status": task.status.value, "message": "research task cancelled"}
