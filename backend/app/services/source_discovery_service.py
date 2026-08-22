from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.enums import (
    LicenseStatus,
    PlanStatus,
    SourceDiscoveryCandidateStatus,
    SourceDiscoveryProvider,
    SourceDiscoveryRunStatus,
    SourceStatus,
    SourceTier,
    TaskStatus,
    WorkspaceArtifactStatus,
    WorkspaceInitStatus,
)
from app.models.operation_log import OperationLog
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.source import Source
from app.models.source_discovery import SourceDiscoveryCandidate, SourceDiscoveryRun
from app.models.workspace_artifact import WorkspaceArtifact
from app.schemas.source import SourceUrlCreate
from app.schemas.source_discovery import SourceDiscoveryImportItem, SourceDiscoveryRequest
from app.services.source_ingestion_service import IngestionResult, SourceIngestionError, SourceIngestionService, match_whitelist_policy, normalize_url, validate_public_url

DISCOVERY_GENERATOR_VERSION = "bocha_source_discovery_v1"
BOCHA_WEB_SEARCH_PATH = "/web-search"


@dataclass(frozen=True)
class DiscoveryCandidateInput:
    title: str
    url: str
    normalized_url: str
    site_name: str | None
    snippet: str | None
    summary: str | None
    published_at: datetime | None
    rank: int
    score: int
    source_tier_hint: SourceTier
    license_status_hint: LicenseStatus
    status: SourceDiscoveryCandidateStatus
    import_error: str | None
    raw_candidate: dict


@dataclass(frozen=True)
class DiscoveryResult:
    task_id: UUID
    run: SourceDiscoveryRun
    candidates: list[SourceDiscoveryCandidate]


@dataclass(frozen=True)
class DiscoveryImportResult:
    task_id: UUID
    imported_count: int
    duplicate_count: int
    failed_count: int
    results: list[IngestionResult]
    candidates: list[SourceDiscoveryCandidate]


class SourceDiscoveryError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class SourceDiscoveryService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_runs(self, task_id: UUID) -> list[SourceDiscoveryRun]:
        self._get_task(task_id)
        return list(
            self.session.scalars(select(SourceDiscoveryRun).where(SourceDiscoveryRun.task_id == task_id).order_by(desc(SourceDiscoveryRun.created_at))).all()
        )

    def list_candidates(self, task_id: UUID) -> list[SourceDiscoveryCandidate]:
        self._get_task(task_id)
        return list(
            self.session.scalars(
                select(SourceDiscoveryCandidate).where(SourceDiscoveryCandidate.task_id == task_id).order_by(desc(SourceDiscoveryCandidate.created_at))
            ).all()
        )

    def discover(self, task_id: UUID, payload: SourceDiscoveryRequest) -> DiscoveryResult:
        task = self._get_ready_task(task_id)
        run = SourceDiscoveryRun(
            workspace=task.workspace,
            task=task,
            provider=SourceDiscoveryProvider.BOCHA,
            status=SourceDiscoveryRunStatus.COMPLETED,
            query=payload.query,
            freshness=payload.freshness,
            requested_count=payload.count,
            returned_count=0,
            imported_count=0,
            failed_count=0,
            search_summary=None,
            raw_response={},
            run_metadata={
                "generator_version": DISCOVERY_GENERATOR_VERSION,
                "summary_requested": payload.summary,
                "provider_endpoint": "bocha_web_search",
            },
            created_by=payload.created_by,
        )
        self.session.add(run)
        self.session.flush()

        try:
            response = bocha_web_search(
                query=payload.query,
                freshness=payload.freshness,
                summary=payload.summary,
                count=payload.count,
            )
            candidate_inputs = parse_bocha_candidates(response)
        except SourceDiscoveryError as error:
            run.status = SourceDiscoveryRunStatus.FAILED
            run.failed_count = 1
            run.raw_response = {"error": str(error), "status_code": error.status_code}
            run.run_metadata = {
                **run.run_metadata,
                "failure_reason": str(error),
                "failed_at": utc_now_iso(),
            }
            self._write_operation_log(
                task,
                payload.created_by,
                "source_discovery_failed",
                "source_discovery_run",
                str(run.run_id),
                {
                    "run_id": str(run.run_id),
                    "provider": run.provider.value,
                    "query": run.query,
                    "failure_reason": str(error),
                    "generator_version": DISCOVERY_GENERATOR_VERSION,
                },
            )
            self.session.commit()
            raise

        run.returned_count = len(candidate_inputs)
        run.search_summary = read_bocha_search_summary(response)
        run.raw_response = safe_raw_response(response)

        candidates: list[SourceDiscoveryCandidate] = []
        for item in candidate_inputs:
            candidate = self._upsert_candidate(task, run, item, payload.created_by)
            candidates.append(candidate)

        artifact = self._write_discovery_artifact(task, run, candidates)
        self._write_operation_log(
            task,
            payload.created_by,
            "source_discovery_completed",
            "source_discovery_run",
            str(run.run_id),
            {
                "run_id": str(run.run_id),
                "provider": run.provider.value,
                "query": run.query,
                "candidate_count": len(candidates),
                "artifact_id": str(artifact.artifact_id),
                "generator_version": DISCOVERY_GENERATOR_VERSION,
            },
        )
        self.session.commit()
        return DiscoveryResult(task_id=task.task_id, run=run, candidates=candidates)

    def import_candidates(self, task_id: UUID, items: list[SourceDiscoveryImportItem], created_by: str) -> DiscoveryImportResult:
        task = self._get_ready_task(task_id)
        ingestion_service = SourceIngestionService(self.session)
        results: list[IngestionResult] = []
        candidates: list[SourceDiscoveryCandidate] = []
        imported_count = 0
        duplicate_count = 0
        failed_count = 0

        for item in items:
            candidate = self._get_candidate(task.task_id, item.candidate_id)
            candidates.append(candidate)
            if candidate.status == SourceDiscoveryCandidateStatus.IMPORTED and candidate.source_id is not None:
                duplicate_count += 1
                candidate.import_error = "该候选来源已导入。"
                continue
            if candidate.status == SourceDiscoveryCandidateStatus.BLOCKED:
                failed_count += 1
                candidate.import_error = candidate.import_error or "该候选来源不符合公开 URL 接入规则。"
                continue

            payload = SourceUrlCreate(
                source_url=candidate.url,
                source_type=item.source_type,
                source_name=candidate.title,
                publisher=candidate.site_name,
                published_at=candidate.published_at,
                license_status=item.license_status or LicenseStatus(candidate.license_status_hint),
                tier=item.tier or SourceTier(candidate.source_tier_hint),
                description=build_candidate_description(candidate),
                created_by=created_by,
            )
            try:
                result = ingestion_service.ingest_url(task.task_id, payload)
            except SourceIngestionError as error:
                failed_count += 1
                candidate.status = SourceDiscoveryCandidateStatus.FAILED
                candidate.import_error = str(error)
                self.session.flush()
                continue

            results.append(result)
            candidate.source = result.source
            candidate.import_error = None
            if result.duplicate_of_source_id is not None:
                duplicate_count += 1
                candidate.status = SourceDiscoveryCandidateStatus.DUPLICATE
            elif result.source.status in {SourceStatus.BLOCKED, SourceStatus.FAILED}:
                failed_count += 1
                candidate.status = SourceDiscoveryCandidateStatus.BLOCKED if result.source.status == SourceStatus.BLOCKED else SourceDiscoveryCandidateStatus.FAILED
                candidate.import_error = result.source.failure_reason
            else:
                imported_count += 1
                candidate.status = SourceDiscoveryCandidateStatus.IMPORTED
            self.session.flush()

        run_ids = {candidate.run_id for candidate in candidates}
        for run_id in run_ids:
            run = self.session.get(SourceDiscoveryRun, run_id)
            if run is not None:
                run.imported_count = len(
                    [
                        candidate
                        for candidate in self.session.scalars(select(SourceDiscoveryCandidate).where(SourceDiscoveryCandidate.run_id == run.run_id)).all()
                        if candidate.status == SourceDiscoveryCandidateStatus.IMPORTED
                    ]
                )
                run.failed_count = len(
                    [
                        candidate
                        for candidate in self.session.scalars(select(SourceDiscoveryCandidate).where(SourceDiscoveryCandidate.run_id == run.run_id)).all()
                        if candidate.status in {SourceDiscoveryCandidateStatus.BLOCKED, SourceDiscoveryCandidateStatus.FAILED}
                    ]
                )

        self._write_operation_log(
            task,
            created_by,
            "source_discovery_candidates_imported",
            "source_discovery_candidate",
            ",".join(str(item.candidate_id) for item in items),
            {
                "candidate_ids": [str(item.candidate_id) for item in items],
                "imported_count": imported_count,
                "duplicate_count": duplicate_count,
                "failed_count": failed_count,
            },
        )
        self.session.commit()
        return DiscoveryImportResult(
            task_id=task.task_id,
            imported_count=imported_count,
            duplicate_count=duplicate_count,
            failed_count=failed_count,
            results=results,
            candidates=candidates,
        )

    def _get_task(self, task_id: UUID) -> ResearchTask:
        task = self.session.get(ResearchTask, task_id)
        if task is None:
            raise SourceDiscoveryError("未找到研究任务。", status_code=404)
        return task

    def _get_ready_task(self, task_id: UUID) -> ResearchTask:
        task = self._get_task(task_id)
        if task.workspace is None:
            raise SourceDiscoveryError("共享工作区尚未初始化，请先确认研究计划。", status_code=409)
        if task.workspace.init_status != WorkspaceInitStatus.READY:
            raise SourceDiscoveryError("共享工作区尚未就绪，请稍后重试或检查任务详情。", status_code=409)
        latest_plan = self.session.scalars(
            select(ResearchPlan).where(ResearchPlan.task_id == task.task_id).order_by(desc(ResearchPlan.created_at))
        ).first()
        if latest_plan is None or latest_plan.status != PlanStatus.CONFIRMED:
            raise SourceDiscoveryError("研究计划尚未确认，不能进行资料发现。", status_code=409)
        if task.status not in {TaskStatus.READY_FOR_INGESTION, TaskStatus.INGESTING}:
            task.status = TaskStatus.READY_FOR_INGESTION
        return task

    def _get_candidate(self, task_id: UUID, candidate_id: UUID) -> SourceDiscoveryCandidate:
        candidate = self.session.get(SourceDiscoveryCandidate, candidate_id)
        if candidate is None or candidate.task_id != task_id:
            raise SourceDiscoveryError("未找到资料发现候选来源。", status_code=404)
        return candidate

    def _upsert_candidate(
        self,
        task: ResearchTask,
        run: SourceDiscoveryRun,
        item: DiscoveryCandidateInput,
        created_by: str,
    ) -> SourceDiscoveryCandidate:
        existing_source = self.session.scalars(
            select(Source).where(Source.task_id == task.task_id, Source.normalized_url == item.normalized_url).order_by(Source.created_at)
        ).first()
        existing_candidate = self.session.scalars(
            select(SourceDiscoveryCandidate).where(
                SourceDiscoveryCandidate.task_id == task.task_id,
                SourceDiscoveryCandidate.normalized_url == item.normalized_url,
            )
        ).first()
        status = item.status
        source_id = existing_source.source_id if existing_source is not None else None
        import_error = item.import_error
        if existing_source is not None:
            status = SourceDiscoveryCandidateStatus.DUPLICATE
            import_error = "该 URL 已在来源池中。"
        if existing_candidate is not None and existing_candidate.status == SourceDiscoveryCandidateStatus.IMPORTED and existing_candidate.source_id is not None:
            status = SourceDiscoveryCandidateStatus.IMPORTED
            source_id = existing_candidate.source_id
            import_error = None

        if existing_candidate is None:
            candidate = SourceDiscoveryCandidate(
                run=run,
                workspace=task.workspace,
                task=task,
                source_id=source_id,
                status=status,
                title=item.title,
                url=item.url,
                normalized_url=item.normalized_url,
                site_name=item.site_name,
                snippet=item.snippet,
                summary=item.summary,
                published_at=item.published_at,
                rank=item.rank,
                score=item.score,
                source_tier_hint=item.source_tier_hint.value,
                license_status_hint=item.license_status_hint.value,
                import_error=import_error,
                raw_candidate=item.raw_candidate,
                candidate_metadata={
                    "generator_version": DISCOVERY_GENERATOR_VERSION,
                    "provider": run.provider.value,
                    "discovered_at": utc_now_iso(),
                },
                created_by=created_by,
            )
            self.session.add(candidate)
            self.session.flush()
            return candidate

        existing_candidate.run = run
        existing_candidate.source_id = source_id or existing_candidate.source_id
        existing_candidate.title = item.title
        existing_candidate.url = item.url
        existing_candidate.site_name = item.site_name
        existing_candidate.snippet = item.snippet
        existing_candidate.summary = item.summary
        existing_candidate.published_at = item.published_at
        existing_candidate.rank = item.rank
        existing_candidate.score = item.score
        existing_candidate.source_tier_hint = item.source_tier_hint.value
        existing_candidate.license_status_hint = item.license_status_hint.value
        existing_candidate.raw_candidate = item.raw_candidate
        existing_candidate.import_error = import_error
        existing_candidate.status = status
        existing_candidate.candidate_metadata = {
            **existing_candidate.candidate_metadata,
            "generator_version": DISCOVERY_GENERATOR_VERSION,
            "provider": run.provider.value,
            "rediscovered_at": utc_now_iso(),
        }
        self.session.flush()
        return existing_candidate

    def _write_discovery_artifact(
        self,
        task: ResearchTask,
        run: SourceDiscoveryRun,
        candidates: list[SourceDiscoveryCandidate],
    ) -> WorkspaceArtifact:
        artifact = WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type="source_discovery_snapshot",
            owner_agent_id="DeepScout",
            status=WorkspaceArtifactStatus.READY,
            artifact_metadata={
                "run_id": str(run.run_id),
                "provider": run.provider.value,
                "query": run.query,
                "candidate_count": len(candidates),
                "candidate_ids": [str(candidate.candidate_id) for candidate in candidates],
                "generator_version": DISCOVERY_GENERATOR_VERSION,
            },
        )
        self.session.add(artifact)
        self.session.flush()
        return artifact

    def _write_operation_log(self, task: ResearchTask, actor_id: str, action: str, target_type: str, target_id: str, details: dict) -> None:
        self.session.add(
            OperationLog(
                task=task,
                actor_id=actor_id,
                action=action,
                target_type=target_type,
                target_id=target_id,
                details=details,
            )
        )


def bocha_web_search(*, query: str, freshness: str | None, summary: bool, count: int) -> dict:
    if not settings.bocha_api_key:
        raise SourceDiscoveryError("缺少博查 API Key，请配置 BOCHA_API_KEY 后重试。", status_code=500)
    payload = {
        "query": query,
        "summary": summary,
        "count": count,
    }
    if freshness:
        payload["freshness"] = freshness
    try:
        with httpx.Client(timeout=settings.bocha_search_timeout_seconds) as client:
            response = client.post(
                f"{settings.bocha_base_url.rstrip('/')}{BOCHA_WEB_SEARCH_PATH}",
                headers={"Authorization": f"Bearer {settings.bocha_api_key}", "Content-Type": "application/json"},
                json=payload,
            )
            response.raise_for_status()
            body = response.json()
    except httpx.HTTPStatusError as error:
        raise SourceDiscoveryError(f"博查搜索请求失败：HTTP {error.response.status_code}", status_code=502) from error
    except (httpx.HTTPError, ValueError) as error:
        raise SourceDiscoveryError("博查搜索请求失败，请稍后重试。", status_code=502) from error
    if not isinstance(body, dict):
        raise SourceDiscoveryError("博查搜索返回格式异常，请稍后重试。", status_code=502)
    return body


def parse_bocha_candidates(response: dict) -> list[DiscoveryCandidateInput]:
    values = read_candidate_values(response)
    candidates: list[DiscoveryCandidateInput] = []
    seen_urls: set[str] = set()
    for index, item in enumerate(values, start=1):
        if not isinstance(item, dict):
            continue
        url = read_first_string(item, ["url", "link", "displayUrl"])
        if not url:
            continue
        normalized_url = normalize_url(url)
        if normalized_url in seen_urls:
            continue
        seen_urls.add(normalized_url)
        block_reason = validate_public_url(normalized_url)
        title = read_first_string(item, ["name", "title"]) or normalized_url
        site_name = read_first_string(item, ["siteName", "site_name", "host", "publisher"])
        snippet = read_first_string(item, ["snippet", "description"])
        summary = read_first_string(item, ["summary", "pageSummary"])
        published_at = parse_datetime(read_first_string(item, ["datePublished", "dateLastCrawled", "published_at", "publishedAt"]))
        tier, license_status = infer_source_policy(normalized_url, site_name)
        candidates.append(
            DiscoveryCandidateInput(
                title=title[:500],
                url=url,
                normalized_url=normalized_url,
                site_name=site_name[:255] if site_name else None,
                snippet=snippet,
                summary=summary,
                published_at=published_at,
                rank=index,
                score=score_candidate(index=index, tier=tier, block_reason=block_reason),
                source_tier_hint=tier,
                license_status_hint=license_status,
                status=SourceDiscoveryCandidateStatus.BLOCKED if block_reason else SourceDiscoveryCandidateStatus.CANDIDATE,
                import_error=block_reason,
                raw_candidate=safe_raw_response(item),
            )
        )
    return candidates


def read_candidate_values(response: dict) -> list:
    web_pages = response.get("webPages")
    if isinstance(web_pages, dict) and isinstance(web_pages.get("value"), list):
        return web_pages["value"]
    data = response.get("data")
    if isinstance(data, dict):
        web_pages = data.get("webPages")
        if isinstance(web_pages, dict) and isinstance(web_pages.get("value"), list):
            return web_pages["value"]
        if isinstance(data.get("value"), list):
            return data["value"]
    if isinstance(response.get("results"), list):
        return response["results"]
    return []


def read_bocha_search_summary(response: dict) -> str | None:
    return read_first_string(response, ["summary", "answer"]) or read_first_string(response.get("data") if isinstance(response.get("data"), dict) else {}, ["summary", "answer"])


def read_first_string(record: object, keys: list[str]) -> str | None:
    if not isinstance(record, dict):
        return None
    for key in keys:
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def infer_source_policy(url: str, site_name: str | None) -> tuple[SourceTier, LicenseStatus]:
    policy = match_whitelist_policy(url)
    if policy is not None:
        return policy.tier, policy.license_status
    host = url.split("/")[2].lower() if "://" in url else ""
    if host.endswith(".gov.cn") or host.endswith(".gov") or host.endswith(".edu.cn"):
        return SourceTier.TIER_1, LicenseStatus.PUBLIC
    trusted_keywords = ("交易所", "统计", "协会", "研究院", "government", "statistics", "exchange")
    if site_name and any(keyword.lower() in site_name.lower() for keyword in trusted_keywords):
        return SourceTier.TIER_2, LicenseStatus.PUBLIC
    return SourceTier.TIER_3, LicenseStatus.PUBLIC


def score_candidate(*, index: int, tier: SourceTier, block_reason: str | None) -> int:
    if block_reason:
        return 0
    tier_bonus = {
        SourceTier.TIER_1: 30,
        SourceTier.TIER_2: 20,
        SourceTier.TIER_3: 10,
        SourceTier.TIER_4: 0,
    }[tier]
    rank_score = max(0, 70 - (index - 1) * 4)
    return min(100, rank_score + tier_bonus)


def build_candidate_description(candidate: SourceDiscoveryCandidate) -> str:
    parts = ["由博查资料发现导入。"]
    if candidate.summary:
        parts.append(f"摘要：{candidate.summary}")
    elif candidate.snippet:
        parts.append(f"摘要：{candidate.snippet}")
    parts.append("注意：搜索摘要只作为来源线索，证据以实际抓取解析正文为准。")
    return "\n".join(parts)


def safe_raw_response(value: object) -> dict:
    return value if isinstance(value, dict) else {"value": value}


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.strip()
    if not normalized:
        return None
    if normalized.endswith("Z"):
        normalized = f"{normalized[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        try:
            parsed = datetime.strptime(normalized[:10], "%Y-%m-%d")
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
