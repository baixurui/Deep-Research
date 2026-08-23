from __future__ import annotations

import csv
import hashlib
import html
import ipaddress
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import BytesIO, StringIO
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.enums import (
    AccessMethod,
    LicenseStatus,
    PlanStatus,
    SourceStatus,
    SourceTier,
    SourceType,
    TaskStatus,
    WorkspaceArtifactStatus,
    WorkspaceInitStatus,
    WorkspacePoolStatus,
)
from app.models.operation_log import OperationLog
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.source import Source
from app.models.workspace_artifact import WorkspaceArtifact
from app.schemas.source import SourceUrlCreate
from app.services.agent_run_service import AgentRunService

MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024
MAX_TASK_UPLOAD_BYTES = 500 * 1024 * 1024
MAX_URL_BYTES = 5 * 1024 * 1024
SUPPORTED_FILE_EXTENSIONS = ["pdf", "docx", "xlsx", "csv", "pptx", "txt", "md", "markdown"]
BLOCKED_URL_KEYWORDS = ["login", "signin", "auth", "captcha", "paywall", "subscribe", "vip", "会员", "登录", "验证码", "付费"]
TEXT_CONTENT_TYPES = ("text/", "application/json", "application/xml", "application/xhtml+xml", "application/csv")


@dataclass(frozen=True)
class WhitelistPolicy:
    key: str
    name: str
    domains: tuple[str, ...]
    publisher: str
    tier: SourceTier
    license_status: LicenseStatus


WHITELIST_POLICIES: tuple[WhitelistPolicy, ...] = (
    WhitelistPolicy("stats", "国家统计局", ("stats.gov.cn", "data.stats.gov.cn"), "国家统计局", SourceTier.TIER_1, LicenseStatus.PUBLIC),
    WhitelistPolicy("gov", "中国政府网", ("gov.cn", "www.gov.cn"), "中国政府网", SourceTier.TIER_1, LicenseStatus.PUBLIC),
    WhitelistPolicy("ndrc", "国家发改委", ("ndrc.gov.cn", "www.ndrc.gov.cn"), "国家发展和改革委员会", SourceTier.TIER_1, LicenseStatus.PUBLIC),
    WhitelistPolicy("miit", "工业和信息化部", ("miit.gov.cn", "www.miit.gov.cn"), "工业和信息化部", SourceTier.TIER_1, LicenseStatus.PUBLIC),
    WhitelistPolicy("mofcom", "商务部", ("mofcom.gov.cn", "www.mofcom.gov.cn"), "商务部", SourceTier.TIER_1, LicenseStatus.PUBLIC),
    WhitelistPolicy("pbc", "中国人民银行", ("pbc.gov.cn", "www.pbc.gov.cn"), "中国人民银行", SourceTier.TIER_1, LicenseStatus.PUBLIC),
    WhitelistPolicy("cninfo", "巨潮资讯", ("cninfo.com.cn", "www.cninfo.com.cn"), "巨潮资讯", SourceTier.TIER_1, LicenseStatus.PUBLIC),
    WhitelistPolicy("sse", "上交所公告", ("sse.com.cn", "www.sse.com.cn"), "上海证券交易所", SourceTier.TIER_1, LicenseStatus.PUBLIC),
    WhitelistPolicy("szse", "深交所公告", ("szse.cn", "www.szse.cn"), "深圳证券交易所", SourceTier.TIER_1, LicenseStatus.PUBLIC),
    WhitelistPolicy("eastmoney", "东方财富公开数据", ("eastmoney.com", "www.eastmoney.com"), "东方财富", SourceTier.TIER_2, LicenseStatus.PUBLIC),
)


@dataclass(frozen=True)
class ParsedDocument:
    text: str
    parser: str
    warnings: list[str]


@dataclass(frozen=True)
class FetchedDocument:
    final_url: str
    content: bytes
    content_type: str
    status_code: int


@dataclass(frozen=True)
class IngestionResult:
    source: Source
    artifact_ids: list
    duplicate_of_source_id: object | None = None


class SourceIngestionError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class SourceIngestionService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_sources(self, task_id) -> list[Source]:
        if self.session.get(ResearchTask, task_id) is None:
            raise SourceIngestionError("Research task not found", status_code=404)
        statement = select(Source).where(Source.task_id == task_id).order_by(desc(Source.created_at))
        return list(self.session.scalars(statement).all())

    def ingest_url(self, task_id, payload: SourceUrlCreate) -> IngestionResult:
        task = self._get_ready_task(task_id)
        normalized_url = normalize_url(str(payload.source_url))
        policy = match_whitelist_policy(normalized_url)
        input_summary = url_ingestion_agent_input_summary(
            task=task,
            payload=payload,
            normalized_url=normalized_url,
            policy_key=policy.key if policy else None,
        )
        if payload.source_type == SourceType.WHITELIST and policy is None:
            return self._create_blocked_url_source(
                task=task,
                payload=payload,
                normalized_url=normalized_url,
                reason="指定 URL 不在当前白名单来源范围内。",
            )

        blocked_reason = validate_public_url(normalized_url)
        if blocked_reason:
            return self._create_blocked_url_source(task=task, payload=payload, normalized_url=normalized_url, reason=blocked_reason)

        existing = self._find_existing_url(task.task_id, normalized_url)
        if existing is not None:
            self._record_duplicate(existing, {"kind": "url", "url": normalized_url, "created_by": payload.created_by})
            AgentRunService(self.session).record(
                task=task,
                agent_id="DeepScout",
                input_summary=input_summary,
                output_summary=source_ingestion_agent_output_summary(existing, [], duplicate_of_source_id=existing.source_id, action="url_ingestion"),
                status="succeeded",
                handoff_to="DataAnalyst",
            )
            self.session.commit()
            return IngestionResult(source=existing, artifact_ids=[], duplicate_of_source_id=existing.source_id)

        source = Source(
            task=task,
            workspace=task.workspace,
            source_type=payload.source_type,
            source_name=payload.source_name or policy.name if policy else payload.source_name or urlparse(normalized_url).netloc,
            source_url=str(payload.source_url),
            normalized_url=normalized_url,
            publisher=payload.publisher or (policy.publisher if policy else None),
            published_at=payload.published_at,
            license_status=policy.license_status if policy else payload.license_status,
            access_method=AccessMethod.WEB_FETCH,
            tier=payload.tier or (policy.tier if policy else SourceTier.TIER_3),
            status=SourceStatus.PROCESSING,
            description=payload.description,
            created_by=payload.created_by,
            source_metadata={"ingestion_history": [{"kind": "url", "url": normalized_url, "at": utc_now_iso()}]},
        )
        self.session.add(source)
        self.session.flush()

        try:
            fetched = fetch_url(normalized_url)
            fetched_block_reason = validate_fetched_response(fetched)
            if fetched_block_reason:
                source.status = SourceStatus.BLOCKED
                source.license_status = LicenseStatus.RESTRICTED
                source.failure_reason = fetched_block_reason
                self._write_operation_log(task, payload.created_by, "source_blocked", source)
                AgentRunService(self.session).record(
                    task=task,
                    agent_id="DeepScout",
                    input_summary=input_summary,
                    output_summary=source_ingestion_agent_output_summary(source, [], action="url_ingestion"),
                    status="succeeded",
                )
                self.session.commit()
                return IngestionResult(source=source, artifact_ids=[])

            checksum = sha256_hex(fetched.content)
            source.checksum = checksum
            extension = extension_from_url(fetched.final_url, fetched.content_type)
            parsed = parse_content(fetched.content, extension=extension, content_type=fetched.content_type)
            storage_paths = self._store_source_payloads(task.task_id, source.source_id, fetched.content, parsed.text, extension or "html")
            source.status = SourceStatus.READY
            source.latest_collected_at = datetime.now(timezone.utc)
            source.source_url = fetched.final_url
            source.normalized_url = normalize_url(fetched.final_url)
            source.source_metadata = {
                **source.source_metadata,
                "content_type": fetched.content_type,
                "content_length": len(fetched.content),
                "parser": parsed.parser,
                "parse_warnings": parsed.warnings,
                "raw_path": storage_paths["raw_path"],
                "parsed_path": storage_paths["parsed_path"],
                "text_preview": parsed.text[:1000],
                "text_length": len(parsed.text),
                "policy_key": policy.key if policy else None,
            }
            artifact_ids = self._create_artifacts(task, source, storage_paths, parsed, raw_kind="url_snapshot")
            self._mark_source_pool_active(task)
            self._write_operation_log(task, payload.created_by, "source_ingested", source)
            AgentRunService(self.session).record(
                task=task,
                agent_id="DeepScout",
                input_summary=input_summary,
                output_summary=source_ingestion_agent_output_summary(source, artifact_ids, action="url_ingestion"),
                status="succeeded",
                handoff_to="DataAnalyst",
            )
            self.session.commit()
            return IngestionResult(source=source, artifact_ids=artifact_ids)
        except SourceIngestionError as error:
            source.status = SourceStatus.FAILED
            source.failure_reason = str(error)
            self._write_operation_log(task, payload.created_by, "source_failed", source)
            AgentRunService(self.session).record(
                task=task,
                agent_id="DeepScout",
                input_summary=input_summary,
                output_summary=source_ingestion_agent_output_summary(source, [], action="url_ingestion"),
                status="failed",
                failure_reason=str(error),
            )
            self.session.commit()
            return IngestionResult(source=source, artifact_ids=[])

    def ingest_file(
        self,
        task_id,
        *,
        filename: str,
        content: bytes,
        source_name: str | None,
        publisher: str | None,
        published_at: datetime | None,
        license_status: LicenseStatus,
        tier: SourceTier,
        description: str | None,
        created_by: str,
        authorization_confirmed: bool,
    ) -> IngestionResult:
        task = self._get_ready_task(task_id)
        if not authorization_confirmed:
            self._record_file_ingestion_failure(
                task,
                filename=filename,
                content_length=len(content),
                created_by=created_by,
                failure_reason="上传资料需要确认已获得使用授权。",
            )
            raise SourceIngestionError("上传资料需要确认已获得使用授权。", status_code=400)
        if not filename:
            self._record_file_ingestion_failure(
                task,
                filename=filename,
                content_length=len(content),
                created_by=created_by,
                failure_reason="上传文件缺少文件名。",
            )
            raise SourceIngestionError("上传文件缺少文件名。", status_code=400)
        if len(content) > MAX_FILE_SIZE_BYTES:
            self._record_file_ingestion_failure(
                task,
                filename=filename,
                content_length=len(content),
                created_by=created_by,
                failure_reason="文件超过 50 MB 单文件上限。",
            )
            raise SourceIngestionError("文件超过 50 MB 单文件上限。", status_code=413)

        extension = Path(filename).suffix.lower().lstrip(".")
        if extension not in SUPPORTED_FILE_EXTENSIONS:
            self._record_file_ingestion_failure(
                task,
                filename=filename,
                content_length=len(content),
                created_by=created_by,
                failure_reason="不支持的文件类型。",
            )
            raise SourceIngestionError("不支持的文件类型。", status_code=415)
        if self._task_uploaded_bytes(task.task_id) + len(content) > MAX_TASK_UPLOAD_BYTES:
            self._record_file_ingestion_failure(
                task,
                filename=filename,
                content_length=len(content),
                created_by=created_by,
                failure_reason="单任务上传资料总量超过 500 MB 上限。",
            )
            raise SourceIngestionError("单任务上传资料总量超过 500 MB 上限。", status_code=413)

        checksum = sha256_hex(content)
        existing = self._find_existing_file(task.task_id, checksum)
        if existing is not None:
            self._record_duplicate(existing, {"kind": "file", "filename": filename, "created_by": created_by})
            AgentRunService(self.session).record(
                task=task,
                agent_id="DeepScout",
                input_summary=file_ingestion_agent_input_summary(task=task, filename=filename, content_length=len(content), created_by=created_by),
                output_summary=source_ingestion_agent_output_summary(existing, [], duplicate_of_source_id=existing.source_id, action="file_ingestion"),
                status="succeeded",
                handoff_to="DataAnalyst",
            )
            self.session.commit()
            return IngestionResult(source=existing, artifact_ids=[], duplicate_of_source_id=existing.source_id)

        parsed = parse_content(content, extension=extension, content_type=content_type_for_extension(extension))
        source = Source(
            task=task,
            workspace=task.workspace,
            source_type=SourceType.FILE,
            source_name=source_name or filename,
            publisher=publisher,
            published_at=published_at,
            license_status=license_status,
            access_method=AccessMethod.UPLOAD,
            checksum=checksum,
            tier=tier,
            status=SourceStatus.READY,
            description=description,
            created_by=created_by,
            source_metadata={
                "original_filename": filename,
                "extension": extension,
                "content_type": content_type_for_extension(extension),
                "content_length": len(content),
                "parser": parsed.parser,
                "parse_warnings": parsed.warnings,
                "authorization_confirmed": authorization_confirmed,
                "ingestion_history": [{"kind": "file", "filename": filename, "at": utc_now_iso()}],
            },
        )
        self.session.add(source)
        self.session.flush()
        storage_paths = self._store_source_payloads(task.task_id, source.source_id, content, parsed.text, extension)
        source.source_metadata = {
            **source.source_metadata,
            "raw_path": storage_paths["raw_path"],
            "parsed_path": storage_paths["parsed_path"],
            "text_preview": parsed.text[:1000],
            "text_length": len(parsed.text),
        }
        artifact_ids = self._create_artifacts(task, source, storage_paths, parsed, raw_kind="uploaded_file")
        self._mark_source_pool_active(task)
        self._write_operation_log(task, created_by, "source_uploaded", source)
        AgentRunService(self.session).record(
            task=task,
            agent_id="DeepScout",
            input_summary=file_ingestion_agent_input_summary(task=task, filename=filename, content_length=len(content), created_by=created_by),
            output_summary=source_ingestion_agent_output_summary(source, artifact_ids, action="file_ingestion"),
            status="succeeded",
            handoff_to="DataAnalyst",
        )
        self.session.commit()
        return IngestionResult(source=source, artifact_ids=artifact_ids)

    def _get_ready_task(self, task_id) -> ResearchTask:
        task = self.session.get(ResearchTask, task_id)
        if task is None:
            raise SourceIngestionError("Research task not found", status_code=404)
        if task.workspace is None:
            raise SourceIngestionError("Shared Workspace is not initialized", status_code=409)
        if task.workspace.init_status != WorkspaceInitStatus.READY:
            raise SourceIngestionError("Shared Workspace is not ready", status_code=409)
        latest_plan = self.session.scalars(
            select(ResearchPlan).where(ResearchPlan.task_id == task.task_id).order_by(desc(ResearchPlan.created_at))
        ).first()
        if latest_plan is None or latest_plan.status != PlanStatus.CONFIRMED:
            raise SourceIngestionError("研究计划尚未确认，不能进入资料接入。", status_code=409)
        if task.status not in {TaskStatus.READY_FOR_INGESTION, TaskStatus.INGESTING}:
            task.status = TaskStatus.READY_FOR_INGESTION
        return task

    def _find_existing_url(self, task_id, normalized_url: str) -> Source | None:
        return self.session.scalars(
            select(Source).where(Source.task_id == task_id, Source.normalized_url == normalized_url).order_by(Source.created_at)
        ).first()

    def _find_existing_file(self, task_id, checksum: str) -> Source | None:
        return self.session.scalars(select(Source).where(Source.task_id == task_id, Source.checksum == checksum).order_by(Source.created_at)).first()

    def _task_uploaded_bytes(self, task_id) -> int:
        total = 0
        statement = select(Source).where(Source.task_id == task_id)
        for source in self.session.scalars(statement).all():
            if source.source_type == SourceType.FILE:
                content_length = source.source_metadata.get("content_length")
                if isinstance(content_length, int):
                    total += content_length
        return total

    def _record_file_ingestion_failure(self, task: ResearchTask, *, filename: str, content_length: int, created_by: str, failure_reason: str) -> None:
        AgentRunService(self.session).record(
            task=task,
            agent_id="DeepScout",
            input_summary=file_ingestion_agent_input_summary(task=task, filename=filename, content_length=content_length, created_by=created_by),
            output_summary={"action": "file_ingestion", "status": SourceStatus.FAILED.value},
            status="failed",
            failure_reason=failure_reason,
        )
        self.session.commit()

    def _create_blocked_url_source(self, *, task: ResearchTask, payload: SourceUrlCreate, normalized_url: str, reason: str) -> IngestionResult:
        policy = match_whitelist_policy(normalized_url)
        input_summary = url_ingestion_agent_input_summary(
            task=task,
            payload=payload,
            normalized_url=normalized_url,
            policy_key=policy.key if policy else None,
        )
        existing = self._find_existing_url(task.task_id, normalized_url)
        if existing is not None:
            self._record_duplicate(existing, {"kind": "blocked_url", "url": normalized_url, "created_by": payload.created_by})
            AgentRunService(self.session).record(
                task=task,
                agent_id="DeepScout",
                input_summary=input_summary,
                output_summary=source_ingestion_agent_output_summary(existing, [], duplicate_of_source_id=existing.source_id, action="url_ingestion"),
                status="succeeded",
                handoff_to="DataAnalyst",
            )
            self.session.commit()
            return IngestionResult(source=existing, artifact_ids=[], duplicate_of_source_id=existing.source_id)

        source = Source(
            task=task,
            workspace=task.workspace,
            source_type=payload.source_type,
            source_name=payload.source_name or policy.name if policy else payload.source_name or urlparse(normalized_url).netloc,
            source_url=str(payload.source_url),
            normalized_url=normalized_url,
            publisher=payload.publisher or (policy.publisher if policy else None),
            published_at=payload.published_at,
            license_status=LicenseStatus.RESTRICTED,
            access_method=AccessMethod.WEB_FETCH,
            tier=payload.tier or (policy.tier if policy else SourceTier.TIER_4),
            status=SourceStatus.BLOCKED,
            failure_reason=reason,
            description=payload.description,
            created_by=payload.created_by,
            source_metadata={"blocked_reason": reason, "ingestion_history": [{"kind": "blocked_url", "url": normalized_url, "at": utc_now_iso()}]},
        )
        self.session.add(source)
        self._mark_source_pool_blocked(task)
        self._write_operation_log(task, payload.created_by, "source_blocked", source)
        AgentRunService(self.session).record(
            task=task,
            agent_id="DeepScout",
            input_summary=input_summary,
            output_summary=source_ingestion_agent_output_summary(source, [], action="url_ingestion"),
            status="succeeded",
        )
        self.session.commit()
        return IngestionResult(source=source, artifact_ids=[])

    def _store_source_payloads(self, task_id, source_id, raw_content: bytes, parsed_text: str, extension: str) -> dict[str, str]:
        source_dir = resolve_storage_root() / "sources" / str(task_id) / str(source_id)
        source_dir.mkdir(parents=True, exist_ok=True)
        raw_path = source_dir / f"raw.{sanitize_extension(extension)}"
        parsed_path = source_dir / "parsed.md"
        raw_path.write_bytes(raw_content)
        parsed_path.write_text(parsed_text, encoding="utf-8")
        return {"raw_path": str(raw_path), "parsed_path": str(parsed_path)}

    def _create_artifacts(self, task: ResearchTask, source: Source, storage_paths: dict[str, str], parsed: ParsedDocument, *, raw_kind: str) -> list:
        raw_artifact = WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type="raw_source_snapshot",
            owner_agent_id="DeepScout",
            status=WorkspaceArtifactStatus.READY,
            artifact_metadata={
                "source_id": str(source.source_id),
                "source_name": source.source_name,
                "kind": raw_kind,
                "path": storage_paths["raw_path"],
                "checksum": source.checksum,
            },
        )
        parsed_artifact = WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type="parsed_document",
            owner_agent_id="DeepScout",
            status=WorkspaceArtifactStatus.READY,
            artifact_metadata={
                "source_id": str(source.source_id),
                "source_name": source.source_name,
                "path": storage_paths["parsed_path"],
                "parser": parsed.parser,
                "warnings": parsed.warnings,
                "text_preview": parsed.text[:1000],
                "text_length": len(parsed.text),
            },
        )
        self.session.add_all([raw_artifact, parsed_artifact])
        self.session.flush()
        return [raw_artifact.artifact_id, parsed_artifact.artifact_id]

    def _record_duplicate(self, source: Source, event: dict) -> None:
        source.duplicate_count += 1
        source.latest_collected_at = datetime.now(timezone.utc)
        history = source.source_metadata.get("ingestion_history", [])
        if not isinstance(history, list):
            history = []
        source.source_metadata = {
            **source.source_metadata,
            "ingestion_history": [*history, {**event, "duplicate": True, "at": utc_now_iso()}],
        }

    def _mark_source_pool_active(self, task: ResearchTask) -> None:
        task.status = TaskStatus.INGESTING
        task.workspace.source_pool_status = WorkspacePoolStatus.ACTIVE
        task.workspace.pool_statuses = {**task.workspace.pool_statuses, "source": WorkspacePoolStatus.ACTIVE.value}

    def _mark_source_pool_blocked(self, task: ResearchTask) -> None:
        if task.workspace.source_pool_status == WorkspacePoolStatus.EMPTY:
            task.workspace.source_pool_status = WorkspacePoolStatus.BLOCKED
            task.workspace.pool_statuses = {**task.workspace.pool_statuses, "source": WorkspacePoolStatus.BLOCKED.value}

    def _write_operation_log(self, task: ResearchTask, actor_id: str, action: str, source: Source) -> None:
        self.session.add(
            OperationLog(
                task=task,
                actor_id=actor_id,
                action=action,
                target_type="source",
                target_id=str(source.source_id),
                details={
                    "source_type": source.source_type.value,
                    "status": source.status.value,
                    "source_name": source.source_name,
                    "source_url": source.source_url,
                    "failure_reason": source.failure_reason,
                },
            )
        )


def url_ingestion_agent_input_summary(*, task: ResearchTask, payload: SourceUrlCreate, normalized_url: str, policy_key: str | None) -> dict:
    return {
        "action": "url_ingestion",
        "task_id": str(task.task_id),
        "source_type": payload.source_type.value,
        "source_name": payload.source_name,
        "normalized_url": normalized_url,
        "license_status": payload.license_status.value,
        "tier": payload.tier.value if payload.tier else None,
        "policy_key": policy_key,
        "created_by": payload.created_by,
    }


def file_ingestion_agent_input_summary(*, task: ResearchTask, filename: str, content_length: int, created_by: str) -> dict:
    return {
        "action": "file_ingestion",
        "task_id": str(task.task_id),
        "filename": filename,
        "extension": Path(filename).suffix.lower().lstrip(".") if filename else None,
        "content_length": content_length,
        "created_by": created_by,
    }


def source_ingestion_agent_output_summary(
    source: Source,
    artifact_ids: list,
    *,
    action: str,
    duplicate_of_source_id: object | None = None,
) -> dict:
    return {
        "action": action,
        "source_id": str(source.source_id),
        "source_type": source.source_type.value,
        "source_name": source.source_name,
        "status": source.status.value,
        "license_status": source.license_status.value,
        "tier": source.tier.value,
        "artifact_count": len(artifact_ids),
        "artifact_ids": [str(artifact_id) for artifact_id in artifact_ids],
        "duplicate_of_source_id": str(duplicate_of_source_id) if duplicate_of_source_id else None,
        "failure_reason": source.failure_reason,
        "parser": source.source_metadata.get("parser"),
        "text_length": source.source_metadata.get("text_length"),
    }


def normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = parsed.path or "/"
    query = urlencode(sorted(parse_qsl(parsed.query, keep_blank_values=True)))
    return urlunparse((scheme, netloc, path, "", query, ""))


def validate_public_url(url: str) -> str | None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return "只支持公开 HTTP/HTTPS URL。"
    if not parsed.hostname:
        return "URL 缺少有效域名。"
    if is_private_or_local_host(parsed.hostname):
        return "不采集本机、内网或私有地址。"
    lowered = url.lower()
    for keyword in BLOCKED_URL_KEYWORDS:
        if keyword.lower() in lowered:
            return "该 URL 疑似需要登录、验证码或付费访问，请上传授权文件或更换来源。"
    return None


def validate_fetched_response(document: FetchedDocument) -> str | None:
    if document.status_code in {401, 402, 403, 407}:
        return "来源返回授权或付费访问限制，未采集正文。"
    if document.status_code >= 400:
        raise SourceIngestionError(f"来源请求失败（HTTP {document.status_code}）。", status_code=502)
    sample = document.content[:20000].decode("utf-8", errors="ignore").lower()
    if any(keyword in sample for keyword in ("captcha", "verify you are human", "paywall", "login required")):
        return "页面内容疑似登录、验证码或付费墙，未采集正文。"
    return None


def is_private_or_local_host(hostname: str) -> bool:
    if hostname in {"localhost", "127.0.0.1", "::1"}:
        return True
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return False
    return address.is_private or address.is_loopback or address.is_link_local


def fetch_url(url: str) -> FetchedDocument:
    try:
        with httpx.Client(follow_redirects=True, timeout=10.0) as client:
            response = client.get(url, headers={"User-Agent": "IndustryAssistant/0.1"})
    except httpx.HTTPError as error:
        raise SourceIngestionError(f"来源请求失败：{error}") from error
    content = response.content[:MAX_URL_BYTES]
    return FetchedDocument(final_url=str(response.url), content=content, content_type=response.headers.get("content-type", ""), status_code=response.status_code)


def parse_content(content: bytes, *, extension: str | None, content_type: str) -> ParsedDocument:
    normalized_extension = (extension or "").lower()
    if normalized_extension == "csv":
        return ParsedDocument(text=csv_to_markdown(decode_text(content)), parser="csv", warnings=[])
    if normalized_extension in {"txt", "md", "markdown"}:
        return ParsedDocument(text=decode_text(content), parser="plain_text", warnings=[])
    if content_type.startswith(TEXT_CONTENT_TYPES):
        text = decode_text(content)
        if "html" in content_type or looks_like_html(text):
            return ParsedDocument(text=html_to_text(text), parser="html_text", warnings=[])
        return ParsedDocument(text=text, parser="plain_text", warnings=[])
    if normalized_extension == "docx":
        return ParsedDocument(text=docx_to_text(content), parser="docx_zip_xml", warnings=[])
    if normalized_extension == "xlsx":
        return ParsedDocument(text=xlsx_to_text(content), parser="xlsx_zip_xml", warnings=[])
    if normalized_extension == "pptx":
        return ParsedDocument(text=pptx_to_text(content), parser="pptx_zip_xml", warnings=[])
    if normalized_extension == "pdf":
        return pdf_to_text(content)
    text = decode_text(content)
    return ParsedDocument(text=text, parser="fallback_text", warnings=["未知文件类型，已按文本兜底解析。"])


def decode_text(content: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._ignored_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style", "noscript"}:
            self._ignored_depth += 1
        if tag in {"p", "br", "li", "tr", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self._ignored_depth > 0:
            self._ignored_depth -= 1
        if tag in {"p", "li", "tr", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._ignored_depth == 0:
            stripped = data.strip()
            if stripped:
                self.parts.append(stripped)


def html_to_text(value: str) -> str:
    parser = TextExtractor()
    parser.feed(value)
    text = html.unescape(" ".join(parser.parts))
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]{2,}", " ", text)).strip()


def looks_like_html(value: str) -> bool:
    return bool(re.search(r"<(html|body|article|section|p|div|table|head)\b", value, re.IGNORECASE))


def csv_to_markdown(value: str) -> str:
    rows = list(csv.reader(StringIO(value)))
    if not rows:
        return ""
    lines = [" | ".join(row) for row in rows[:500]]
    return "\n".join(lines)


def docx_to_text(content: bytes) -> str:
    with zipfile.ZipFile(BytesIO(content)) as archive:
        xml = archive.read("word/document.xml").decode("utf-8", errors="ignore")
    return xml_text_nodes_to_text(xml)


def pptx_to_text(content: bytes) -> str:
    parts: list[str] = []
    with zipfile.ZipFile(BytesIO(content)) as archive:
        for name in sorted(archive.namelist()):
            if name.startswith("ppt/slides/slide") and name.endswith(".xml"):
                parts.append(xml_text_nodes_to_text(archive.read(name).decode("utf-8", errors="ignore")))
    return "\n\n".join(part for part in parts if part.strip())


def xlsx_to_text(content: bytes) -> str:
    with zipfile.ZipFile(BytesIO(content)) as archive:
        shared_strings = read_shared_strings(archive)
        rows: list[str] = []
        for name in sorted(archive.namelist()):
            if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                sheet_xml = archive.read(name).decode("utf-8", errors="ignore")
                rows.append(extract_xlsx_sheet(sheet_xml, shared_strings))
    return "\n\n".join(row for row in rows if row.strip())


def read_shared_strings(archive: zipfile.ZipFile) -> list[str]:
    try:
        xml = archive.read("xl/sharedStrings.xml").decode("utf-8", errors="ignore")
    except KeyError:
        return []
    return re.findall(r"<t[^>]*>(.*?)</t>", xml, flags=re.DOTALL)


def extract_xlsx_sheet(sheet_xml: str, shared_strings: list[str]) -> str:
    rows: list[str] = []
    for row_xml in re.findall(r"<row[^>]*>(.*?)</row>", sheet_xml, flags=re.DOTALL):
        cells: list[str] = []
        for cell_xml in re.findall(r"<c([^>]*)>(.*?)</c>", row_xml, flags=re.DOTALL):
            attrs, body = cell_xml
            value_match = re.search(r"<v>(.*?)</v>", body, flags=re.DOTALL)
            if value_match is None:
                cells.append("")
                continue
            value = html.unescape(value_match.group(1))
            if 't="s"' in attrs:
                try:
                    value = shared_strings[int(value)]
                except (ValueError, IndexError):
                    pass
            cells.append(strip_xml_tags(value))
        rows.append(" | ".join(cells))
    return "\n".join(rows[:500])


def pdf_to_text(content: bytes) -> ParsedDocument:
    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise SourceIngestionError("PDF 解析依赖未安装，请安装 pypdf 后重试。") from error
    reader = PdfReader(BytesIO(content))
    pages: list[str] = []
    for page_number, page in enumerate(reader.pages[:200], start=1):
        text = page.extract_text() or ""
        if text.strip():
            pages.append(f"## Page {page_number}\n{text.strip()}")
    warnings = [] if pages else ["未抽取到可用文本，文件可能是扫描件。"]
    return ParsedDocument(text="\n\n".join(pages), parser="pypdf", warnings=warnings)


def xml_text_nodes_to_text(xml_value: str) -> str:
    text_nodes = re.findall(r"<[^:>]*:?t[^>]*>(.*?)</[^:>]*:?t>", xml_value, flags=re.DOTALL)
    if not text_nodes:
        return strip_xml_tags(xml_value)
    return "\n".join(html.unescape(strip_xml_tags(node)) for node in text_nodes if strip_xml_tags(node).strip())


def strip_xml_tags(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", value)).strip()


def sha256_hex(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def extension_from_url(url: str, content_type: str) -> str | None:
    suffix = Path(urlparse(url).path).suffix.lower().lstrip(".")
    if suffix:
        return suffix
    if "pdf" in content_type:
        return "pdf"
    if "csv" in content_type:
        return "csv"
    if "html" in content_type:
        return "html"
    if content_type.startswith("text/"):
        return "txt"
    return None


def content_type_for_extension(extension: str) -> str:
    return {
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "csv": "text/csv",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "txt": "text/plain",
        "md": "text/markdown",
        "markdown": "text/markdown",
    }.get(extension, "application/octet-stream")


def sanitize_extension(extension: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "", extension)
    return cleaned or "bin"


def match_whitelist_policy(url: str) -> WhitelistPolicy | None:
    hostname = urlparse(url).hostname or ""
    for policy in WHITELIST_POLICIES:
        if any(hostname == domain or hostname.endswith(f".{domain}") for domain in policy.domains):
            return policy
    return None


def resolve_storage_root() -> Path:
    configured = Path(settings.storage_dir)
    if configured.is_absolute():
        return configured
    return Path(__file__).resolve().parents[2] / configured


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
