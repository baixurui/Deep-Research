from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.models.source_discovery import SourceDiscoveryCandidate, SourceDiscoveryRun
from app.schemas.source import SourceIngestionResult, SourceRead
from app.schemas.source_discovery import (
    SourceDiscoveryCandidateRead,
    SourceDiscoveryImportRequest,
    SourceDiscoveryImportResult,
    SourceDiscoveryRequest,
    SourceDiscoveryResult,
    SourceDiscoveryRunRead,
)
from app.services.source_discovery_service import DiscoveryImportResult, DiscoveryResult, SourceDiscoveryError, SourceDiscoveryService

router = APIRouter()


@router.get("/research-tasks/{task_id}/sources/discovery-runs", response_model=list[SourceDiscoveryRunRead])
def list_source_discovery_runs(task_id: UUID, db: Session = Depends(get_db)) -> list[SourceDiscoveryRunRead]:
    runs = run_source_discovery(lambda: SourceDiscoveryService(db).list_runs(task_id))
    return [serialize_run(run) for run in runs]


@router.get("/research-tasks/{task_id}/sources/discovery-candidates", response_model=list[SourceDiscoveryCandidateRead])
def list_source_discovery_candidates(task_id: UUID, db: Session = Depends(get_db)) -> list[SourceDiscoveryCandidateRead]:
    candidates = run_source_discovery(lambda: SourceDiscoveryService(db).list_candidates(task_id))
    return [serialize_candidate(candidate) for candidate in candidates]


@router.post("/research-tasks/{task_id}/sources/discover", response_model=SourceDiscoveryResult, status_code=status.HTTP_201_CREATED)
def discover_sources(task_id: UUID, payload: SourceDiscoveryRequest, db: Session = Depends(get_db)) -> SourceDiscoveryResult:
    result = run_source_discovery(lambda: SourceDiscoveryService(db).discover(task_id, payload))
    return serialize_discovery_result(result)


@router.post("/research-tasks/{task_id}/sources/import-discovered", response_model=SourceDiscoveryImportResult, status_code=status.HTTP_201_CREATED)
def import_discovered_sources(
    task_id: UUID,
    payload: SourceDiscoveryImportRequest,
    db: Session = Depends(get_db),
) -> SourceDiscoveryImportResult:
    result = run_source_discovery(lambda: SourceDiscoveryService(db).import_candidates(task_id, payload.candidates, payload.created_by))
    return serialize_import_result(result)


def run_source_discovery(action):
    try:
        return action()
    except SourceDiscoveryError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def serialize_discovery_result(result: DiscoveryResult) -> SourceDiscoveryResult:
    return SourceDiscoveryResult(
        task_id=result.task_id,
        run=serialize_run(result.run),
        candidates=[serialize_candidate(candidate) for candidate in result.candidates],
    )


def serialize_import_result(result: DiscoveryImportResult) -> SourceDiscoveryImportResult:
    return SourceDiscoveryImportResult(
        task_id=result.task_id,
        imported_count=result.imported_count,
        duplicate_count=result.duplicate_count,
        failed_count=result.failed_count,
        results=[
            SourceIngestionResult(
                source=SourceRead.model_validate(item.source),
                artifact_ids=item.artifact_ids,
                duplicate_of_source_id=item.duplicate_of_source_id,
            )
            for item in result.results
        ],
        candidates=[serialize_candidate(candidate) for candidate in result.candidates],
    )


def serialize_run(run: SourceDiscoveryRun) -> SourceDiscoveryRunRead:
    return SourceDiscoveryRunRead.model_validate(run)


def serialize_candidate(candidate: SourceDiscoveryCandidate) -> SourceDiscoveryCandidateRead:
    return SourceDiscoveryCandidateRead.model_validate(candidate)
