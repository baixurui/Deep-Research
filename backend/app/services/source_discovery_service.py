from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from urllib.parse import urlparse
from uuid import UUID

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.enums import (
    LicenseStatus,
    PlanStatus,
    ReportTemplateKey,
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
from app.services.agent_run_service import AgentRunService
from app.services.report_template_catalog import ReportTemplateDefinition, get_report_template
from app.services.source_ingestion_service import IngestionResult, SourceIngestionError, SourceIngestionService, match_whitelist_policy, normalize_url, validate_public_url

DISCOVERY_GENERATOR_VERSION = "bocha_source_discovery_v2"
BOCHA_WEB_SEARCH_PATH = "/web-search"
LOW_QUALITY_SKIP_REASON = (
    "\u5019\u9009\u6765\u6e90\u53ef\u4fe1\u5ea6\u8f83\u4f4e\uff0c\u5df2\u9ed8\u8ba4\u8df3\u8fc7\uff1b"
    "\u8bf7\u4f18\u5148\u9009\u62e9\u5b98\u65b9\u3001\u534f\u4f1a\u3001\u76d1\u7ba1\u6216\u4ea4\u6613\u6240\u6765\u6e90\u3002"
)
MANUAL_REVIEW_IMPORT_REASON = (
    "\u8be5\u5019\u9009\u6765\u6e90\u4ec5\u4e3a\u4e00\u822c\u516c\u5f00\u7f51\u9875\uff0c"
    "\u9700\u8981\u4eba\u5de5\u786e\u8ba4\u8d28\u91cf\u540e\u624d\u80fd\u5bfc\u5165\u3002"
)
IMPORT_POLICY_RECOMMENDED = "recommended"
IMPORT_POLICY_MANUAL_REVIEW = "manual_review"
IMPORT_POLICY_NOT_IMPORTABLE = "not_importable"


@dataclass(frozen=True)
class DomainTrustRule:
    domain: str
    profile: str
    label: str
    tier: SourceTier
    score_bonus: int


@dataclass(frozen=True)
class LowQualityDomainRule:
    domain: str
    profile: str
    label: str
    penalty: int


@dataclass(frozen=True)
class TemplateDiscoveryContext:
    template_key: ReportTemplateKey
    template_name: str
    template_version: str
    recommended_subjects: tuple[str, ...]
    template_terms: tuple[str, ...]
    suggested_query: str
    query_examples: tuple[str, ...]
    source_priorities: tuple[str, ...]
    boost_domains: tuple[str, ...]
    boost_queries: tuple[str, ...]
    search_focus: str


TRUSTED_DOMAIN_RULES: tuple[DomainTrustRule, ...] = (
    DomainTrustRule("csrc.gov.cn", "official", "\u5b98\u65b9/\u76d1\u7ba1\u6765\u6e90", SourceTier.TIER_1, 45),
    DomainTrustRule("samr.gov.cn", "official", "\u5b98\u65b9/\u76d1\u7ba1\u6765\u6e90", SourceTier.TIER_1, 45),
    DomainTrustRule("customs.gov.cn", "official", "\u5b98\u65b9/\u76d1\u7ba1\u6765\u6e90", SourceTier.TIER_1, 45),
    DomainTrustRule("nea.gov.cn", "official", "\u5b98\u65b9/\u76d1\u7ba1\u6765\u6e90", SourceTier.TIER_1, 45),
    DomainTrustRule("mee.gov.cn", "official", "\u5b98\u65b9/\u76d1\u7ba1\u6765\u6e90", SourceTier.TIER_1, 45),
    DomainTrustRule("most.gov.cn", "official", "\u5b98\u65b9/\u76d1\u7ba1\u6765\u6e90", SourceTier.TIER_1, 45),
    DomainTrustRule("mof.gov.cn", "official", "\u5b98\u65b9/\u76d1\u7ba1\u6765\u6e90", SourceTier.TIER_1, 45),
    DomainTrustRule("caam.org.cn", "industry_association", "\u884c\u4e1a\u534f\u4f1a/\u4ea7\u4e1a\u7ec4\u7ec7", SourceTier.TIER_1, 38),
    DomainTrustRule("cpcaauto.com", "industry_association", "\u884c\u4e1a\u534f\u4f1a/\u4ea7\u4e1a\u7ec4\u7ec7", SourceTier.TIER_1, 38),
    DomainTrustRule("china-ev100.com", "research_institute", "\u4ea7\u4e1a\u7814\u7a76\u673a\u6784", SourceTier.TIER_2, 28),
    DomainTrustRule("hkexnews.hk", "exchange_filing", "\u4ea4\u6613\u6240/\u516c\u544a\u6765\u6e90", SourceTier.TIER_1, 42),
    DomainTrustRule("sse.com.cn", "exchange_filing", "\u4ea4\u6613\u6240/\u516c\u544a\u6765\u6e90", SourceTier.TIER_1, 42),
    DomainTrustRule("szse.cn", "exchange_filing", "\u4ea4\u6613\u6240/\u516c\u544a\u6765\u6e90", SourceTier.TIER_1, 42),
    DomainTrustRule("cninfo.com.cn", "exchange_filing", "\u4ea4\u6613\u6240/\u516c\u544a\u6765\u6e90", SourceTier.TIER_1, 40),
)
LOW_QUALITY_DOMAIN_RULES: tuple[LowQualityDomainRule, ...] = (
    LowQualityDomainRule("book118.com", "low_quality_repository", "\u6587\u5e93/\u4e0b\u8f7d\u7ad9\u6765\u6e90", 55),
    LowQualityDomainRule("doc88.com", "low_quality_repository", "\u6587\u5e93/\u4e0b\u8f7d\u7ad9\u6765\u6e90", 55),
    LowQualityDomainRule("docin.com", "low_quality_repository", "\u6587\u5e93/\u4e0b\u8f7d\u7ad9\u6765\u6e90", 55),
    LowQualityDomainRule("wenku.baidu.com", "low_quality_repository", "\u6587\u5e93/\u4e0b\u8f7d\u7ad9\u6765\u6e90", 55),
    LowQualityDomainRule("360doc.com", "low_quality_repository", "\u6587\u5e93/\u4e0b\u8f7d\u7ad9\u6765\u6e90", 50),
    LowQualityDomainRule("163.com", "self_media_portal", "\u95e8\u6237/\u81ea\u5a92\u4f53\u8f6c\u8f7d", 45),
    LowQualityDomainRule("sohu.com", "self_media_portal", "\u95e8\u6237/\u81ea\u5a92\u4f53\u8f6c\u8f7d", 45),
    LowQualityDomainRule("baijiahao.baidu.com", "self_media_portal", "\u95e8\u6237/\u81ea\u5a92\u4f53\u8f6c\u8f7d", 45),
    LowQualityDomainRule("toutiao.com", "self_media_portal", "\u95e8\u6237/\u81ea\u5a92\u4f53\u8f6c\u8f7d", 45),
    LowQualityDomainRule("mbd.baidu.com", "self_media_portal", "\u95e8\u6237/\u81ea\u5a92\u4f53\u8f6c\u8f7d", 45),
    LowQualityDomainRule("chinabaogao.com", "commercial_report_preview", "\u5546\u4e1a\u62a5\u544a\u9884\u89c8/\u5bfc\u6d41\u7ad9", 40),
    LowQualityDomainRule("chyxx.com", "commercial_report_preview", "\u5546\u4e1a\u62a5\u544a\u9884\u89c8/\u5bfc\u6d41\u7ad9", 40),
    LowQualityDomainRule("huaon.com", "commercial_report_preview", "\u5546\u4e1a\u62a5\u544a\u9884\u89c8/\u5bfc\u6d41\u7ad9", 40),
)
TRUSTED_SITE_KEYWORDS = (
    "\u653f\u5e9c",
    "\u7edf\u8ba1",
    "\u534f\u4f1a",
    "\u7814\u7a76\u9662",
    "\u4ea4\u6613\u6240",
    "\u516c\u544a",
    "government",
    "ministry",
    "statistics",
    "association",
    "institute",
    "exchange",
    "regulatory",
)
TRUSTED_BOOST_DOMAINS = ("miit.gov.cn", "stats.gov.cn", "caam.org.cn", "cpcaauto.com", "ndrc.gov.cn", "gov.cn")
TEMPLATE_DISCOVERY_TERMS: dict[ReportTemplateKey, tuple[str, ...]] = {
    ReportTemplateKey.INDUSTRY_ENTRY: (
        "市场规模",
        "增长趋势",
        "竞争格局",
        "政策监管",
        "产业链",
        "基础设施",
        "用户需求",
        "进入机会",
    ),
    ReportTemplateKey.COMPETITIVE_SCAN: (
        "竞品",
        "竞争格局",
        "玩家",
        "市场份额",
        "产品对比",
        "商业模式",
        "渠道",
        "用户需求",
        "财务经营",
    ),
    ReportTemplateKey.POLICY_IMPACT: (
        "政策",
        "监管",
        "合规",
        "标准",
        "通知",
        "规划",
        "影响",
        "风险",
        "准入",
    ),
}
SUBJECT_DISCOVERY_TERMS: dict[str, tuple[str, ...]] = {
    "市场规模": ("市场规模", "销售额", "销量", "渗透率", "装机量", "保有量", "产量"),
    "增长趋势": ("增长趋势", "同比", "增速", "CAGR", "预测", "趋势"),
    "竞争格局": ("竞争格局", "玩家", "市场份额", "市占率", "集中度", "排名", "竞品"),
    "政策监管": ("政策监管", "政策", "监管", "合规", "标准", "通知", "规划", "准入"),
    "基础设施": ("基础设施", "产业链", "供应链", "渠道", "生态", "配套"),
    "用户需求": ("用户需求", "用户画像", "需求", "客群", "满意度", "使用场景"),
    "财务经营": ("财务经营", "收入", "利润", "毛利率", "价格", "商业模式", "经营指标"),
    "综合事实": ("综合事实", "事件", "案例", "背景", "现状"),
}
TEMPLATE_BOOST_DOMAINS: dict[ReportTemplateKey, tuple[str, ...]] = {
    ReportTemplateKey.INDUSTRY_ENTRY: ("miit.gov.cn", "stats.gov.cn", "caam.org.cn", "cpcaauto.com"),
    ReportTemplateKey.COMPETITIVE_SCAN: ("cninfo.com.cn", "sse.com.cn", "szse.cn", "hkexnews.hk"),
    ReportTemplateKey.POLICY_IMPACT: ("miit.gov.cn", "ndrc.gov.cn", "samr.gov.cn", "gov.cn"),
}
TEMPLATE_SOURCE_PRIORITIES: dict[ReportTemplateKey, tuple[str, ...]] = {
    ReportTemplateKey.INDUSTRY_ENTRY: ("统计部门与政府公开数据", "行业协会与产业组织", "监管政策与基础设施资料"),
    ReportTemplateKey.COMPETITIVE_SCAN: ("交易所公告与公司披露", "行业协会玩家数据", "产品能力、渠道和用户需求资料"),
    ReportTemplateKey.POLICY_IMPACT: ("政策发布机关与监管部门", "国家标准、规划和通知", "政策影响相关行业协会与公开统计"),
}
MAX_TEMPLATE_BOOST_QUERIES = 4
CANDIDATE_STATUS_SORT_PRIORITY = {
    SourceDiscoveryCandidateStatus.IMPORTED: 0,
    SourceDiscoveryCandidateStatus.CANDIDATE: 0,
    SourceDiscoveryCandidateStatus.DUPLICATE: 1,
    SourceDiscoveryCandidateStatus.FAILED: 2,
    SourceDiscoveryCandidateStatus.SKIPPED: 3,
    SourceDiscoveryCandidateStatus.BLOCKED: 4,
}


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
    quality_metadata: dict


@dataclass(frozen=True)
class CandidateQualityAssessment:
    score: int
    tier: SourceTier
    license_status: LicenseStatus
    status: SourceDiscoveryCandidateStatus
    import_error: str | None
    metadata: dict


@dataclass(frozen=True)
class TemplateRelevanceAssessment:
    score: int
    matched_subjects: tuple[str, ...]
    matched_terms: tuple[str, ...]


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
        candidates = list(
            self.session.scalars(
                select(SourceDiscoveryCandidate).where(SourceDiscoveryCandidate.task_id == task_id).order_by(desc(SourceDiscoveryCandidate.created_at))
            ).all()
        )
        return sort_stored_candidates(candidates)

    def get_discovery_suggestion(self, task_id: UUID) -> TemplateDiscoveryContext:
        task = self._get_task(task_id)
        return build_template_discovery_context(task)

    def discover(self, task_id: UUID, payload: SourceDiscoveryRequest) -> DiscoveryResult:
        task = self._get_ready_task(task_id)
        template_context = build_template_discovery_context(task, query=payload.query)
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
                "report_template": template_context.template_key.value,
                "template_name": template_context.template_name,
                "template_version": template_context.template_version,
                "template_suggested_query": template_context.suggested_query,
                "template_terms": list(template_context.template_terms),
                "recommended_subjects": list(template_context.recommended_subjects),
                "source_priorities": list(template_context.source_priorities),
                "boost_domains": list(template_context.boost_domains),
                "boost_queries": list(template_context.boost_queries),
                "search_focus": template_context.search_focus,
            },
            created_by=payload.created_by,
        )
        self.session.add(run)
        self.session.flush()

        try:
            response = bocha_discovery_search(
                query=payload.query,
                freshness=payload.freshness,
                summary=payload.summary,
                count=payload.count,
                template_context=template_context,
            )
            candidate_inputs = parse_bocha_candidates(response, query=payload.query, template_context=template_context)[: payload.count]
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
                    "report_template": template_context.template_key.value,
                    "template_name": template_context.template_name,
                },
            )
            AgentRunService(self.session).record(
                task=task,
                agent_id="DeepScout",
                input_summary=discovery_agent_input_summary(run),
                output_summary={
                    "action": "source_discovery",
                    "discovery_run_id": str(run.run_id),
                    "provider": run.provider.value,
                    "status": run.status.value,
                    "returned_count": run.returned_count,
                    "failed_count": run.failed_count,
                    "generator_version": DISCOVERY_GENERATOR_VERSION,
                    "report_template": template_context.template_key.value,
                    "template_name": template_context.template_name,
                },
                status="failed",
                failure_reason=str(error),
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
                "report_template": template_context.template_key.value,
                "template_name": template_context.template_name,
            },
        )
        AgentRunService(self.session).record(
            task=task,
            agent_id="DeepScout",
            input_summary=discovery_agent_input_summary(run),
            output_summary={
                "action": "source_discovery",
                "discovery_run_id": str(run.run_id),
                "provider": run.provider.value,
                "status": run.status.value,
                "candidate_count": len(candidates),
                "status_counts": candidate_status_counts(candidates),
                "artifact_id": str(artifact.artifact_id),
                "generator_version": DISCOVERY_GENERATOR_VERSION,
                "report_template": template_context.template_key.value,
                "template_name": template_context.template_name,
            },
            status="succeeded",
            handoff_to="DataAnalyst",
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
            if candidate.status in {SourceDiscoveryCandidateStatus.BLOCKED, SourceDiscoveryCandidateStatus.SKIPPED}:
                failed_count += 1
                candidate.import_error = candidate.import_error or "该候选来源不符合公开 URL 接入规则。"
                continue

            if candidate_requires_quality_confirmation(candidate) and not item.quality_confirmed:
                failed_count += 1
                candidate.import_error = MANUAL_REVIEW_IMPORT_REASON
                self.session.flush()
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
        AgentRunService(self.session).record(
            task=task,
            agent_id="DeepScout",
            input_summary={
                "action": "import_discovered_sources",
                "candidate_count": len(items),
                "candidate_ids": [str(item.candidate_id) for item in items],
                "created_by": created_by,
            },
            output_summary={
                "action": "import_discovered_sources",
                "imported_count": imported_count,
                "duplicate_count": duplicate_count,
                "failed_count": failed_count,
                "source_ids": [str(result.source.source_id) for result in results],
                "candidate_status_counts": candidate_status_counts(candidates),
            },
            status="succeeded" if failed_count == 0 else "failed",
            failure_reason="部分候选来源导入失败。" if failed_count else None,
            handoff_to="DataAnalyst" if imported_count else None,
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
                    "quality": item.quality_metadata,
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
            "quality": item.quality_metadata,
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
                "report_template": run.run_metadata.get("report_template"),
                "template_name": run.run_metadata.get("template_name"),
                "recommended_subjects": run.run_metadata.get("recommended_subjects"),
                "boost_queries": run.run_metadata.get("boost_queries"),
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


def discovery_agent_input_summary(run: SourceDiscoveryRun) -> dict:
    return {
        "action": "source_discovery",
        "task_id": str(run.task_id),
        "provider": run.provider.value,
        "query": run.query,
        "freshness": run.freshness,
        "requested_count": run.requested_count,
        "summary_requested": run.run_metadata.get("summary_requested"),
        "report_template": run.run_metadata.get("report_template"),
        "template_name": run.run_metadata.get("template_name"),
        "recommended_subjects": run.run_metadata.get("recommended_subjects"),
        "boost_queries": run.run_metadata.get("boost_queries"),
    }


def candidate_status_counts(candidates: list[SourceDiscoveryCandidate]) -> dict[str, int]:
    counts = {status.value: 0 for status in SourceDiscoveryCandidateStatus}
    for candidate in candidates:
        counts[candidate.status.value] = counts.get(candidate.status.value, 0) + 1
    return {status: count for status, count in counts.items() if count > 0}


def build_template_discovery_context(task: ResearchTask, *, query: str | None = None) -> TemplateDiscoveryContext:
    template = get_report_template(task.report_template)
    template_terms = build_template_terms(template)
    suggested_query = build_template_suggested_query(task, template, template_terms)
    effective_query = query.strip() if query and query.strip() else suggested_query
    boost_domains = build_template_boost_domains(template.key)
    return TemplateDiscoveryContext(
        template_key=template.key,
        template_name=template.name,
        template_version=template.version,
        recommended_subjects=template.recommended_subjects,
        template_terms=template_terms,
        suggested_query=suggested_query,
        query_examples=build_template_query_examples(task, template, template_terms, suggested_query),
        source_priorities=TEMPLATE_SOURCE_PRIORITIES.get(template.key, TEMPLATE_SOURCE_PRIORITIES[ReportTemplateKey.INDUSTRY_ENTRY]),
        boost_domains=boost_domains,
        boost_queries=tuple(build_template_boost_queries(effective_query, template_terms=template_terms, boost_domains=boost_domains)),
        search_focus=build_template_search_focus(template),
    )


def build_template_terms(template: ReportTemplateDefinition) -> tuple[str, ...]:
    terms: list[str] = []
    terms.extend(template.recommended_subjects)
    terms.extend(TEMPLATE_DISCOVERY_TERMS.get(template.key, ()))
    for subject in template.recommended_subjects:
        terms.extend(SUBJECT_DISCOVERY_TERMS.get(subject, ()))
    return tuple(unique_preserve_order(term for term in terms if term.strip()))[:28]


def build_template_suggested_query(task: ResearchTask, template: ReportTemplateDefinition, template_terms: tuple[str, ...]) -> str:
    query_parts = [
        task.industry_name,
        task.region,
        task.time_range,
        *template.recommended_subjects[:4],
        *terms_missing_from_query(" ".join(template.recommended_subjects[:4]), template_terms)[:3],
    ]
    return trim_search_query(" ".join(unique_preserve_order(part for part in query_parts if part.strip())))


def build_template_query_examples(
    task: ResearchTask,
    template: ReportTemplateDefinition,
    template_terms: tuple[str, ...],
    suggested_query: str,
) -> tuple[str, ...]:
    priority = TEMPLATE_SOURCE_PRIORITIES.get(template.key, TEMPLATE_SOURCE_PRIORITIES[ReportTemplateKey.INDUSTRY_ENTRY])[0]
    examples = [
        suggested_query,
        trim_search_query(" ".join(unique_preserve_order([task.industry_name, task.region, task.time_range, *template_terms[:4]]))),
        trim_search_query(" ".join(unique_preserve_order([task.industry_name, task.region, priority, *template.recommended_subjects[:2]]))),
    ]
    return tuple(unique_preserve_order(example for example in examples if example.strip()))


def build_template_search_focus(template: ReportTemplateDefinition) -> str:
    return "、".join(template.recommended_subjects[:4])


def build_template_boost_domains(template_key: ReportTemplateKey) -> tuple[str, ...]:
    template_domains = TEMPLATE_BOOST_DOMAINS.get(template_key, ())
    return tuple(unique_preserve_order([*template_domains, *TRUSTED_BOOST_DOMAINS]))[:MAX_TEMPLATE_BOOST_QUERIES]


def build_template_boost_queries(query: str, *, template_terms: tuple[str, ...], boost_domains: tuple[str, ...]) -> list[str]:
    lowered = query.lower()
    if "site:" in lowered:
        return []
    suffix_terms = terms_missing_from_query(query, template_terms)[:3]
    boosted_query = trim_search_query(" ".join(unique_preserve_order([query, *suffix_terms])))
    return [f"site:{domain} {boosted_query}" for domain in boost_domains]


def template_discovery_metadata(context: TemplateDiscoveryContext) -> dict:
    return {
        "report_template": context.template_key.value,
        "template_name": context.template_name,
        "template_version": context.template_version,
        "recommended_subjects": list(context.recommended_subjects),
        "template_terms": list(context.template_terms),
        "suggested_query": context.suggested_query,
        "query_examples": list(context.query_examples),
        "source_priorities": list(context.source_priorities),
        "boost_domains": list(context.boost_domains),
        "boost_queries": list(context.boost_queries),
        "search_focus": context.search_focus,
    }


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


def bocha_discovery_search(
    *,
    query: str,
    freshness: str | None,
    summary: bool,
    count: int,
    template_context: TemplateDiscoveryContext | None = None,
) -> dict:
    responses = [
        {
            "kind": "main",
            "query": query,
            "response": bocha_web_search(query=query, freshness=freshness, summary=summary, count=count),
        }
    ]
    failures: list[dict] = []
    boost_count = max(1, min(3, count // 2))
    for boost_query in build_discovery_boost_queries(query, template_context=template_context):
        try:
            responses.append(
                {
                    "kind": "template_trusted_domain_boost" if template_context is not None else "trusted_domain_boost",
                    "query": boost_query,
                    "response": bocha_web_search(query=boost_query, freshness=freshness, summary=summary, count=boost_count),
                }
            )
        except SourceDiscoveryError as error:
            failures.append({"query": boost_query, "error": str(error), "status_code": error.status_code})
    return merge_bocha_discovery_responses(responses, failures, template_context=template_context)


def build_trusted_boost_queries(query: str) -> list[str]:
    lowered = query.lower()
    if "site:" in lowered:
        return []
    return [f"site:{domain} {query}" for domain in TRUSTED_BOOST_DOMAINS]


def build_discovery_boost_queries(query: str, *, template_context: TemplateDiscoveryContext | None = None) -> list[str]:
    if template_context is None:
        return build_trusted_boost_queries(query)
    return list(template_context.boost_queries)


def merge_bocha_discovery_responses(
    responses: list[dict],
    failures: list[dict],
    *,
    template_context: TemplateDiscoveryContext | None = None,
) -> dict:
    merged_values: list[dict] = []
    seen_urls: set[str] = set()
    for response_item in responses:
        response = response_item["response"]
        for candidate in read_candidate_values(response):
            if not isinstance(candidate, dict):
                continue
            url = read_first_string(candidate, ["url", "link", "displayUrl"])
            if not url:
                continue
            normalized_url = normalize_url(url)
            if normalized_url in seen_urls:
                continue
            seen_urls.add(normalized_url)
            merged_values.append({**candidate, "_discovery_query": response_item["query"], "_discovery_query_kind": response_item["kind"]})

    main_response = responses[0]["response"] if responses else {}
    return {
        "webPages": {"value": merged_values},
        "summary": read_bocha_search_summary(main_response),
        "source_discovery": {
            "strategy": "main_plus_template_trusted_domain_boosts" if template_context is not None else "main_plus_trusted_domain_boosts",
            "queries": [{"kind": item["kind"], "query": item["query"]} for item in responses],
            "boost_failures": failures,
            "template_context": template_discovery_metadata(template_context) if template_context is not None else None,
        },
    }


def parse_bocha_candidates(
    response: dict,
    *,
    query: str = "",
    template_context: TemplateDiscoveryContext | None = None,
) -> list[DiscoveryCandidateInput]:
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
        assessment = assess_candidate_quality(
            index=index,
            query=query,
            normalized_url=normalized_url,
            site_name=site_name,
            title=title,
            snippet=snippet,
            summary=summary,
            block_reason=block_reason,
            template_context=template_context,
        )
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
                score=assessment.score,
                source_tier_hint=assessment.tier,
                license_status_hint=assessment.license_status,
                status=assessment.status,
                import_error=assessment.import_error,
                raw_candidate=safe_raw_response(item),
                quality_metadata=assessment.metadata,
            )
        )
    return rerank_candidate_inputs(candidates)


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


def assess_candidate_quality(
    *,
    index: int,
    query: str,
    normalized_url: str,
    site_name: str | None,
    title: str,
    snippet: str | None,
    summary: str | None,
    block_reason: str | None,
    template_context: TemplateDiscoveryContext | None = None,
) -> CandidateQualityAssessment:
    profile = classify_source_profile(normalized_url, site_name)
    candidate_text = " ".join([title, site_name or "", snippet or "", summary or ""])
    relevance_score = score_query_relevance(query, candidate_text)
    template_relevance = score_template_relevance(template_context, candidate_text)
    rank_score = max(0, 45 - (index - 1) * 3)
    score = clamp_score(rank_score + profile["score_bonus"] + relevance_score + template_relevance.score - profile["penalty"])
    status = SourceDiscoveryCandidateStatus.CANDIDATE
    import_error = None
    penalties = list(profile["penalties"])

    if block_reason:
        status = SourceDiscoveryCandidateStatus.BLOCKED
        score = 0
        import_error = block_reason
        penalties.append(block_reason)
    elif profile["skip"]:
        status = SourceDiscoveryCandidateStatus.SKIPPED
        score = min(score, 35)
        import_error = LOW_QUALITY_SKIP_REASON
    elif relevance_score == 0 and profile["tier"] in {SourceTier.TIER_3, SourceTier.TIER_4}:
        score = max(0, score - 10)
        penalties.append("\u4e0e\u641c\u7d22\u8bcd\u4e3b\u9898\u5339\u914d\u8f83\u5f31")
    if template_context is not None and template_relevance.score == 0 and profile["tier"] in {SourceTier.TIER_3, SourceTier.TIER_4}:
        penalties.append(f"与{template_context.template_name}重点主题匹配较弱")

    import_policy = import_policy_for_quality(status=status, tier=profile["tier"], profile=profile["profile"], score=score)
    metadata = {
        "profile": profile["profile"],
        "label": profile["label"],
        "domain": profile["host"],
        "import_policy": import_policy,
        "default_selected": import_policy == IMPORT_POLICY_RECOMMENDED,
        "signals": [*profile["signals"], *relevance_signals(relevance_score), *template_relevance_signals(template_context, template_relevance)],
        "penalties": penalties,
        "recommendation": recommendation_for_quality_status(status, profile["label"]),
        "template": template_quality_metadata(template_context, template_relevance),
        "template_relevance_score": template_relevance.score,
        "matched_template_subjects": list(template_relevance.matched_subjects),
        "matched_template_terms": list(template_relevance.matched_terms),
        "score_breakdown": {
            "rank": rank_score,
            "source_trust": profile["score_bonus"] - profile["penalty"],
            "query_relevance": relevance_score,
            "template_relevance": template_relevance.score,
            "final": score,
        },
    }
    return CandidateQualityAssessment(
        score=score,
        tier=profile["tier"],
        license_status=profile["license_status"],
        status=status,
        import_error=import_error,
        metadata=metadata,
    )


def classify_source_profile(url: str, site_name: str | None) -> dict:
    policy = match_whitelist_policy(url)
    host = hostname_from_url(url)
    if policy is not None:
        return {
            "profile": "official" if policy.tier == SourceTier.TIER_1 else "trusted_database",
            "label": "\u5b98\u65b9/\u767d\u540d\u5355\u6765\u6e90",
            "host": host,
            "tier": policy.tier,
            "license_status": policy.license_status,
            "score_bonus": 45 if policy.tier == SourceTier.TIER_1 else 30,
            "penalty": 0,
            "signals": ["\u547d\u4e2d\u6765\u6e90\u767d\u540d\u5355"],
            "penalties": [],
            "skip": False,
        }

    for rule in TRUSTED_DOMAIN_RULES:
        if host_matches(host, rule.domain):
            return {
                "profile": rule.profile,
                "label": rule.label,
                "host": host,
                "tier": rule.tier,
                "license_status": LicenseStatus.PUBLIC,
                "score_bonus": rule.score_bonus,
                "penalty": 0,
                "signals": ["\u547d\u4e2d\u9ad8\u53ef\u4fe1\u57df\u540d"],
                "penalties": [],
                "skip": False,
            }

    if host.endswith(".gov.cn") or host.endswith(".gov"):
        return {
            "profile": "official",
            "label": "\u5b98\u65b9/\u76d1\u7ba1\u6765\u6e90",
            "host": host,
            "tier": SourceTier.TIER_1,
            "license_status": LicenseStatus.PUBLIC,
            "score_bonus": 42,
            "penalty": 0,
            "signals": ["\u653f\u5e9c\u57df\u540d"],
            "penalties": [],
            "skip": False,
        }

    if host.endswith(".edu.cn"):
        return {
            "profile": "academic",
            "label": "\u9ad8\u6821/\u7814\u7a76\u6765\u6e90",
            "host": host,
            "tier": SourceTier.TIER_2,
            "license_status": LicenseStatus.PUBLIC,
            "score_bonus": 25,
            "penalty": 0,
            "signals": ["\u6559\u80b2/\u7814\u7a76\u57df\u540d"],
            "penalties": [],
            "skip": False,
        }

    for rule in LOW_QUALITY_DOMAIN_RULES:
        if host_matches(host, rule.domain):
            return {
                "profile": rule.profile,
                "label": rule.label,
                "host": host,
                "tier": SourceTier.TIER_4,
                "license_status": LicenseStatus.PUBLIC,
                "score_bonus": 0,
                "penalty": rule.penalty,
                "signals": [],
                "penalties": [rule.label],
                "skip": True,
            }

    site = (site_name or "").lower()
    if any(keyword.lower() in site for keyword in TRUSTED_SITE_KEYWORDS):
        return {
            "profile": "trusted_publisher",
            "label": "\u53ef\u4fe1\u673a\u6784/\u51fa\u7248\u65b9",
            "host": host,
            "tier": SourceTier.TIER_2,
            "license_status": LicenseStatus.PUBLIC,
            "score_bonus": 22,
            "penalty": 0,
            "signals": ["\u7ad9\u70b9\u540d\u547d\u4e2d\u53ef\u4fe1\u673a\u6784\u5173\u952e\u8bcd"],
            "penalties": [],
            "skip": False,
        }

    return {
        "profile": "general_web",
        "label": "\u4e00\u822c\u516c\u5f00\u7f51\u9875",
        "host": host,
        "tier": SourceTier.TIER_3,
        "license_status": LicenseStatus.PUBLIC,
        "score_bonus": 8,
        "penalty": 0,
        "signals": [],
        "penalties": [],
        "skip": False,
    }


def rerank_candidate_inputs(candidates: list[DiscoveryCandidateInput]) -> list[DiscoveryCandidateInput]:
    ordered = sorted(candidates, key=lambda candidate: (status_sort_priority(candidate.status), -candidate.score, candidate.rank))
    return [
        replace(
            candidate,
            rank=index,
            quality_metadata={**candidate.quality_metadata, "original_rank": candidate.rank, "reranked_rank": index},
        )
        for index, candidate in enumerate(ordered, start=1)
    ]


def import_policy_for_quality(*, status: SourceDiscoveryCandidateStatus, tier: SourceTier, profile: str, score: int) -> str:
    if status in {SourceDiscoveryCandidateStatus.BLOCKED, SourceDiscoveryCandidateStatus.SKIPPED}:
        return IMPORT_POLICY_NOT_IMPORTABLE
    if tier in {SourceTier.TIER_1, SourceTier.TIER_2} and profile != "general_web":
        return IMPORT_POLICY_RECOMMENDED
    if score >= 80 and profile in {"trusted_publisher", "academic"}:
        return IMPORT_POLICY_RECOMMENDED
    return IMPORT_POLICY_MANUAL_REVIEW


def candidate_requires_quality_confirmation(candidate: SourceDiscoveryCandidate) -> bool:
    quality = candidate.candidate_metadata.get("quality")
    if isinstance(quality, dict) and quality.get("import_policy") == IMPORT_POLICY_MANUAL_REVIEW:
        return True
    if isinstance(quality, dict) and quality.get("import_policy") in {IMPORT_POLICY_RECOMMENDED, IMPORT_POLICY_NOT_IMPORTABLE}:
        return False
    return candidate.source_tier_hint in {SourceTier.TIER_3.value, SourceTier.TIER_4.value}


def sort_stored_candidates(candidates: list[SourceDiscoveryCandidate]) -> list[SourceDiscoveryCandidate]:
    return sorted(
        candidates,
        key=lambda candidate: (
            candidate.run.created_at if candidate.run else candidate.created_at,
            -status_sort_priority(candidate.status),
            candidate.score,
            -candidate.rank,
        ),
        reverse=True,
    )


def score_query_relevance(query: str, text: str) -> int:
    terms = query_terms(query)
    if not terms:
        return 0
    haystack = normalize_search_text(text)
    matched = [term for term in terms if normalize_search_text(term) in haystack]
    return min(15, len(set(matched)) * 5)


def score_template_relevance(context: TemplateDiscoveryContext | None, text: str) -> TemplateRelevanceAssessment:
    if context is None:
        return TemplateRelevanceAssessment(score=0, matched_subjects=(), matched_terms=())

    haystack = normalize_search_text(text)
    matched_terms = tuple(unique_preserve_order(term for term in context.template_terms if normalize_search_text(term) in haystack))
    matched_subjects: list[str] = []
    for subject in context.recommended_subjects:
        subject_terms = unique_preserve_order([subject, *SUBJECT_DISCOVERY_TERMS.get(subject, ())])
        if any(normalize_search_text(term) in haystack for term in subject_terms):
            matched_subjects.append(subject)

    score = min(18, min(10, len(matched_subjects) * 4) + min(8, len(matched_terms) * 2))
    return TemplateRelevanceAssessment(
        score=score,
        matched_subjects=tuple(matched_subjects),
        matched_terms=matched_terms[:8],
    )


def query_terms(query: str) -> list[str]:
    return [term for term in re.split(r"[\s,，;；、|/]+", query.strip().lower()) if len(term) >= 2]


def relevance_signals(relevance_score: int) -> list[str]:
    return ["\u4e0e\u641c\u7d22\u8bcd\u4e3b\u9898\u5339\u914d"] if relevance_score > 0 else []


def template_relevance_signals(context: TemplateDiscoveryContext | None, assessment: TemplateRelevanceAssessment) -> list[str]:
    if context is None or assessment.score == 0:
        return []
    matched = list(assessment.matched_subjects[:3]) or list(assessment.matched_terms[:3])
    if not matched:
        return []
    return [f"匹配{context.template_name}模板主题：{'、'.join(matched)}"]


def template_quality_metadata(context: TemplateDiscoveryContext | None, assessment: TemplateRelevanceAssessment) -> dict | None:
    if context is None:
        return None
    return {
        "key": context.template_key.value,
        "name": context.template_name,
        "version": context.template_version,
        "recommended_subjects": list(context.recommended_subjects),
        "matched_subjects": list(assessment.matched_subjects),
        "matched_terms": list(assessment.matched_terms),
    }


def recommendation_for_quality_status(status: SourceDiscoveryCandidateStatus, label: str) -> str:
    if status == SourceDiscoveryCandidateStatus.SKIPPED:
        return LOW_QUALITY_SKIP_REASON
    if status == SourceDiscoveryCandidateStatus.BLOCKED:
        return "\u5019\u9009 URL \u4e0d\u7b26\u5408\u516c\u5f00\u8bbf\u95ee\u89c4\u5219\uff0c\u8bf7\u66f4\u6362\u6765\u6e90\u6216\u4e0a\u4f20\u6388\u6743\u6587\u4ef6\u3002"
    return f"\u5efa\u8bae\u4f18\u5148\u5bfc\u5165\uff1a{label}\u3002"


def status_sort_priority(status: SourceDiscoveryCandidateStatus) -> int:
    return CANDIDATE_STATUS_SORT_PRIORITY.get(status, 9)


def hostname_from_url(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def host_matches(host: str, suffix: str) -> bool:
    return host == suffix or host.endswith(f".{suffix}")


def normalize_search_text(value: str) -> str:
    return re.sub(r"\s+", "", value.lower())


def terms_missing_from_query(query: str, terms: tuple[str, ...]) -> list[str]:
    normalized_query = normalize_search_text(query)
    return [term for term in terms if normalize_search_text(term) not in normalized_query]


def trim_search_query(query: str) -> str:
    return re.sub(r"\s+", " ", query).strip()[:500]


def unique_preserve_order(values) -> list[str]:
    seen: set[str] = set()
    unique_values: list[str] = []
    for value in values:
        item = str(value).strip()
        if not item:
            continue
        key = normalize_search_text(item)
        if key in seen:
            continue
        seen.add(key)
        unique_values.append(item)
    return unique_values


def clamp_score(value: int) -> int:
    return max(0, min(100, value))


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
