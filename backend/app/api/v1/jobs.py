from __future__ import annotations

from celery.result import AsyncResult
from fastapi import APIRouter

from app.workers.celery_app import celery_app

router = APIRouter()


@router.get("/jobs/{job_id}")
def get_job_status(job_id: str) -> dict:
    result = AsyncResult(job_id, app=celery_app)
    state = result.state
    if state == "SUCCESS":
        return {"job_id": job_id, "status": "succeeded", "result": result.result}
    if state == "FAILURE":
        return {"job_id": job_id, "status": "failed", "error": str(result.result)}
    if state == "STARTED":
        return {"job_id": job_id, "status": "running"}
    return {"job_id": job_id, "status": "queued"}
