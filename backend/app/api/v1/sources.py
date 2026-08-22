from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db
from app.models.enums import LicenseStatus, SourceTier
from app.schemas.source import SourceBatchCreate, SourceBatchResult, SourceIngestionResult, SourcePolicy, SourcePolicyRead, SourceRead, SourceUrlCreate
from app.services.source_ingestion_service import (
    BLOCKED_URL_KEYWORDS,
    MAX_FILE_SIZE_BYTES,
    MAX_TASK_UPLOAD_BYTES,
    SUPPORTED_FILE_EXTENSIONS,
    WHITELIST_POLICIES,
    IngestionResult,
    SourceIngestionError,
    SourceIngestionService,
)

router = APIRouter()


@router.get("/source-policies", response_model=SourcePolicyRead)
def get_source_policy() -> SourcePolicyRead:
    return SourcePolicyRead(
        supported_file_types=SUPPORTED_FILE_EXTENSIONS,
        max_file_size_mb=MAX_FILE_SIZE_BYTES // 1024 // 1024,
        max_task_upload_mb=MAX_TASK_UPLOAD_BYTES // 1024 // 1024,
        blocked_url_keywords=BLOCKED_URL_KEYWORDS,
        whitelist_sources=[
            SourcePolicy(
                key=policy.key,
                name=policy.name,
                domains=list(policy.domains),
                publisher=policy.publisher,
                tier=policy.tier,
                license_status=policy.license_status,
            )
            for policy in WHITELIST_POLICIES
        ],
    )


@router.get("/research-tasks/{task_id}/sources", response_model=list[SourceRead])
def list_sources(task_id: UUID, db: Session = Depends(get_db)) -> list[SourceRead]:
    sources = run_ingestion(lambda: SourceIngestionService(db).list_sources(task_id))
    return [SourceRead.model_validate(source) for source in sources]


@router.post("/research-tasks/{task_id}/sources/url", response_model=SourceIngestionResult, status_code=status.HTTP_201_CREATED)
def ingest_url_source(task_id: UUID, payload: SourceUrlCreate, db: Session = Depends(get_db)) -> SourceIngestionResult:
    return serialize_result(run_ingestion(lambda: SourceIngestionService(db).ingest_url(task_id, payload)))


@router.post("/research-tasks/{task_id}/sources/batch", response_model=SourceBatchResult, status_code=status.HTTP_201_CREATED)
def ingest_source_batch(task_id: UUID, payload: SourceBatchCreate, db: Session = Depends(get_db)) -> SourceBatchResult:
    service = SourceIngestionService(db)
    results = [serialize_result(run_ingestion(lambda item=item: service.ingest_url(task_id, item))) for item in payload.sources]
    return SourceBatchResult(results=results)


@router.post("/research-tasks/{task_id}/sources/files", response_model=SourceIngestionResult, status_code=status.HTTP_201_CREATED)
async def upload_source_file(
    task_id: UUID,
    file: UploadFile = File(...),
    source_name: str | None = Form(default=None),
    publisher: str | None = Form(default=None),
    published_at: datetime | None = Form(default=None),
    license_status: LicenseStatus = Form(default=LicenseStatus.USER_UPLOADED),
    tier: SourceTier = Form(default=SourceTier.TIER_2),
    description: str | None = Form(default=None),
    created_by: str = Form(default="local-user"),
    authorization_confirmed: bool = Form(default=False),
    db: Session = Depends(get_db),
) -> SourceIngestionResult:
    content = await file.read()
    result = run_ingestion(
        lambda: SourceIngestionService(db).ingest_file(
            task_id,
            filename=file.filename or "",
            content=content,
            source_name=source_name,
            publisher=publisher,
            published_at=published_at,
            license_status=license_status,
            tier=tier,
            description=description,
            created_by=created_by,
            authorization_confirmed=authorization_confirmed,
        )
    )
    return serialize_result(result)


def run_ingestion(action):
    try:
        return action()
    except SourceIngestionError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def serialize_result(result: IngestionResult) -> SourceIngestionResult:
    return SourceIngestionResult(
        source=SourceRead.model_validate(result.source),
        artifact_ids=result.artifact_ids,
        duplicate_of_source_id=result.duplicate_of_source_id,
    )
