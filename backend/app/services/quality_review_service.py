from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.citation_trace import CitationTrace
from app.models.enums import CitationSupportStatus, QualityReviewStatus, WorkspaceArtifactStatus, WorkspaceInitStatus, WorkspacePoolStatus
from app.models.operation_log import OperationLog
from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.review_record import ReviewRecord
from app.models.workspace_artifact import WorkspaceArtifact
from app.services.agent_run_service import AgentRunService
from app.services.citation_trace_service import CitationTraceService

QUALITY_REVIEW_GENERATOR_VERSION = "rule_based_quality_gate_v1"


@dataclass(frozen=True)
class QualityReviewThresholds:
    min_citation_coverage_percent: int = 85
    min_direct_support_percent: int = 60
    max_weak_support_percent: int = 30
    min_quality_score: int = 75
    allow_missing_evidence: bool = False
    allow_source_unavailable: bool = False

    def as_dict(self) -> dict:
        return {
            "min_citation_coverage_percent": self.min_citation_coverage_percent,
            "min_direct_support_percent": self.min_direct_support_percent,
            "max_weak_support_percent": self.max_weak_support_percent,
            "min_quality_score": self.min_quality_score,
            "allow_missing_evidence": self.allow_missing_evidence,
            "allow_source_unavailable": self.allow_source_unavailable,
        }


@dataclass(frozen=True)
class QualityReviewRunSummary:
    task_id: UUID
    draft_id: UUID
    created: bool
    review: ReviewRecord


class QualityReviewError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class QualityReviewService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_reviews(self, task_id: UUID, draft_id: UUID) -> list[ReviewRecord]:
        self._get_task(task_id)
        self._get_draft(task_id, draft_id)
        return self._load_reviews(draft_id)

    def get_latest_review(self, task_id: UUID) -> QualityReviewRunSummary:
        self._get_task(task_id)
        draft = self._latest_draft(task_id)
        if draft is None:
            raise QualityReviewError("暂无报告初稿，请先生成。", status_code=404)
        review = self._latest_review(draft.draft_id)
        if review is None:
            raise QualityReviewError("暂无质量门禁记录，请先运行。", status_code=404)
        return QualityReviewRunSummary(task_id=task_id, draft_id=draft.draft_id, created=False, review=review)

    def run_review(
        self,
        task_id: UUID,
        draft_id: UUID,
        *,
        thresholds: QualityReviewThresholds,
        force: bool = False,
        auto_trace: bool = True,
        created_by: str = "local-user",
    ) -> QualityReviewRunSummary:
        task = self._get_ready_task(task_id)
        draft = self._get_draft(task_id, draft_id)
        traces = self._load_traces(draft.draft_id)
        if not traces:
            if not auto_trace:
                raise QualityReviewError("暂无引用溯源，请先生成后再运行质量门禁。", status_code=409)
            trace_result = CitationTraceService(self.session).trace_draft(task_id, draft_id, created_by=created_by)
            traces = trace_result.traces

        input_fingerprint = fingerprint_review_inputs(draft, traces, thresholds)
        existing = self._latest_review(draft.draft_id)
        if existing and not force and existing.input_fingerprint == input_fingerprint:
            AgentRunService(self.session).record(
                task=task,
                agent_id="CriticMaster",
                input_summary=quality_review_input_summary(
                    task_id=task_id,
                    draft_id=draft_id,
                    thresholds=thresholds,
                    force=force,
                    auto_trace=auto_trace,
                    created_by=created_by,
                ),
                output_summary=quality_review_output_summary(existing, created=False, artifact_id=None),
                status="succeeded",
                handoff_to="HumanReviewer" if existing.status != QualityReviewStatus.PASSED else "LeadWriter",
            )
            self.session.commit()
            return QualityReviewRunSummary(task_id=task_id, draft_id=draft.draft_id, created=False, review=existing)

        review = build_quality_review(
            task=task,
            draft=draft,
            traces=traces,
            thresholds=thresholds,
            created_by=created_by,
            input_fingerprint=input_fingerprint,
        )
        self.session.add(review)
        self.session.flush()

        artifact = self._write_review_artifact(task, draft, review, created_by)
        self._write_operation_log(task, draft, review, created_by, artifact)
        update_review_pool_status(task.workspace, review.status)
        AgentRunService(self.session).record(
            task=task,
            agent_id="CriticMaster",
            input_summary=quality_review_input_summary(
                task_id=task_id,
                draft_id=draft_id,
                thresholds=thresholds,
                force=force,
                auto_trace=auto_trace,
                created_by=created_by,
            ),
            output_summary=quality_review_output_summary(review, created=True, artifact_id=artifact.artifact_id),
            status="succeeded",
            handoff_to="HumanReviewer" if review.status != QualityReviewStatus.PASSED else "LeadWriter",
        )
        self.session.commit()

        return QualityReviewRunSummary(task_id=task_id, draft_id=draft.draft_id, created=True, review=review)

    def _get_task(self, task_id: UUID) -> ResearchTask:
        task = self.session.get(ResearchTask, task_id)
        if task is None:
            raise QualityReviewError("未找到研究任务。", status_code=404)
        return task

    def _get_ready_task(self, task_id: UUID) -> ResearchTask:
        task = self._get_task(task_id)
        if task.workspace is None:
            raise QualityReviewError("共享工作区尚未初始化，请先确认研究计划。", status_code=409)
        if task.workspace.init_status != WorkspaceInitStatus.READY:
            raise QualityReviewError("共享工作区尚未就绪，请稍后重试或检查任务详情。", status_code=409)
        return task

    def _get_draft(self, task_id: UUID, draft_id: UUID) -> ReportDraft:
        draft = self.session.get(ReportDraft, draft_id)
        if draft is None or draft.task_id != task_id:
            raise QualityReviewError("报告初稿不存在。", status_code=404)
        return draft

    def _latest_draft(self, task_id: UUID) -> ReportDraft | None:
        return self.session.scalars(select(ReportDraft).where(ReportDraft.task_id == task_id).order_by(desc(ReportDraft.version))).first()

    def _load_traces(self, draft_id: UUID) -> list[CitationTrace]:
        return list(
            self.session.scalars(
                select(CitationTrace).where(CitationTrace.draft_id == draft_id).order_by(CitationTrace.sort_order, CitationTrace.citation_label)
            ).all()
        )

    def _load_reviews(self, draft_id: UUID) -> list[ReviewRecord]:
        return list(self.session.scalars(select(ReviewRecord).where(ReviewRecord.draft_id == draft_id).order_by(desc(ReviewRecord.created_at))).all())

    def _latest_review(self, draft_id: UUID) -> ReviewRecord | None:
        return self.session.scalars(select(ReviewRecord).where(ReviewRecord.draft_id == draft_id).order_by(desc(ReviewRecord.created_at))).first()

    def _write_review_artifact(self, task: ResearchTask, draft: ReportDraft, review: ReviewRecord, created_by: str) -> WorkspaceArtifact:
        artifact = WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type="quality_review_snapshot",
            owner_agent_id="CriticMaster",
            status=WorkspaceArtifactStatus.READY,
            artifact_metadata={
                "draft_id": str(draft.draft_id),
                "draft_version": draft.version,
                "review_id": str(review.review_id),
                "review_status": review.status.value,
                "score": review.score,
                "input_fingerprint": review.input_fingerprint,
                "generator_version": QUALITY_REVIEW_GENERATOR_VERSION,
                "created_by": created_by,
            },
        )
        self.session.add(artifact)
        self.session.flush()
        return artifact

    def _write_operation_log(
        self,
        task: ResearchTask,
        draft: ReportDraft,
        review: ReviewRecord,
        actor_id: str,
        artifact: WorkspaceArtifact,
    ) -> None:
        self.session.add(
            OperationLog(
                task=task,
                actor_id=actor_id,
                action="quality_review_completed",
                target_type="report_draft",
                target_id=str(draft.draft_id),
                details={
                    "artifact_id": str(artifact.artifact_id),
                    "review_id": str(review.review_id),
                    "review_status": review.status.value,
                    "score": review.score,
                    "blocker_count": review.blocker_count,
                    "warning_count": review.warning_count,
                    "citation_coverage_percent": review.citation_coverage_percent,
                    "direct_support_percent": review.direct_support_percent,
                    "generator_version": QUALITY_REVIEW_GENERATOR_VERSION,
                },
            )
        )


def quality_review_input_summary(
    *,
    task_id: UUID,
    draft_id: UUID,
    thresholds: QualityReviewThresholds,
    force: bool,
    auto_trace: bool,
    created_by: str,
) -> dict:
    return {
        "action": "quality_review",
        "task_id": str(task_id),
        "draft_id": str(draft_id),
        "thresholds": thresholds.as_dict(),
        "force": force,
        "auto_trace": auto_trace,
        "created_by": created_by,
    }


def quality_review_output_summary(review: ReviewRecord, *, created: bool, artifact_id: UUID | None) -> dict:
    return {
        "action": "quality_review",
        "created": created,
        "review_id": str(review.review_id),
        "artifact_id": str(artifact_id) if artifact_id else None,
        "review_status": review.status.value,
        "score": review.score,
        "blocker_count": review.blocker_count,
        "warning_count": review.warning_count,
        "citation_coverage_percent": review.citation_coverage_percent,
        "direct_support_percent": review.direct_support_percent,
        "weak_support_percent": review.weak_support_percent,
        "generator_version": QUALITY_REVIEW_GENERATOR_VERSION,
    }


def build_quality_review(
    *,
    task: ResearchTask,
    draft: ReportDraft,
    traces: list[CitationTrace],
    thresholds: QualityReviewThresholds,
    created_by: str,
    input_fingerprint: str,
) -> ReviewRecord:
    metrics = summarize_review_inputs(draft, traces)
    checks = build_checks(metrics, thresholds)
    findings = build_findings(traces, draft)
    section_reviews = build_section_reviews(draft, traces)
    blocker_count = sum(1 for check in checks if check["severity"] == "blocker" and check["status"] == "failed")
    warning_count = sum(1 for check in checks if check["severity"] == "warning" and check["status"] in {"warning", "failed"})
    required_actions = build_required_actions(checks, findings)
    score = calculate_quality_score(metrics, thresholds)
    status = decide_review_status(blocker_count=blocker_count, warning_count=warning_count, score=score, thresholds=thresholds)
    decision_reason = decision_reason_for(status, score, blocker_count, warning_count)

    return ReviewRecord(
        workspace=task.workspace,
        task=task,
        draft=draft,
        status=status,
        score=score,
        decision_reason=decision_reason,
        citation_coverage_percent=metrics["citation_coverage_percent"],
        direct_support_percent=metrics["direct_support_percent"],
        weak_support_percent=metrics["weak_support_percent"],
        claim_count=metrics["claim_count"],
        citation_count=metrics["citation_count"],
        blocker_count=blocker_count,
        warning_count=warning_count,
        input_fingerprint=input_fingerprint,
        thresholds=thresholds.as_dict(),
        checks=checks,
        findings=findings,
        section_reviews=section_reviews,
        required_actions=required_actions,
        review_metadata={
            "generator_version": QUALITY_REVIEW_GENERATOR_VERSION,
            "generated_at": utc_now_iso(),
            "draft_version": draft.version,
            "citation_trace_ids": [str(trace.citation_id) for trace in traces],
        },
        created_by=created_by,
    )


def summarize_review_inputs(draft: ReportDraft, traces: list[CitationTrace]) -> dict[str, int]:
    claim_ids = {trace.claim_id for trace in traces}
    cited_claim_ids = {trace.claim_id for trace in traces if trace.support_status != CitationSupportStatus.MISSING_EVIDENCE}
    direct_claim_ids = {trace.claim_id for trace in traces if trace.support_status == CitationSupportStatus.DIRECT_SUPPORT}
    weak_claim_ids = {trace.claim_id for trace in traces if trace.support_status == CitationSupportStatus.WEAK_SUPPORT}
    claim_count = len(claim_ids)
    weak_support_count = sum(1 for trace in traces if trace.support_status == CitationSupportStatus.WEAK_SUPPORT)
    missing_evidence_count = sum(1 for trace in traces if trace.support_status == CitationSupportStatus.MISSING_EVIDENCE)
    source_unavailable_count = sum(1 for trace in traces if trace.support_status == CitationSupportStatus.SOURCE_UNAVAILABLE)
    section_needs_evidence_count = sum(1 for section in draft.sections if section.get("status") == "needs_evidence" or section.get("missing_evidence_note"))
    return {
        "citation_count": len(traces),
        "claim_count": claim_count,
        "cited_claim_count": len(cited_claim_ids),
        "direct_support_count": sum(1 for trace in traces if trace.support_status == CitationSupportStatus.DIRECT_SUPPORT),
        "direct_claim_count": len(direct_claim_ids),
        "weak_support_count": weak_support_count,
        "weak_claim_count": len(weak_claim_ids),
        "missing_evidence_count": missing_evidence_count,
        "source_unavailable_count": source_unavailable_count,
        "section_count": len(draft.sections),
        "section_needs_evidence_count": section_needs_evidence_count,
        "citation_coverage_percent": round((len(cited_claim_ids) / claim_count) * 100) if claim_count else 0,
        "direct_support_percent": round((len(direct_claim_ids) / claim_count) * 100) if claim_count else 0,
        "weak_support_percent": round((len(weak_claim_ids) / claim_count) * 100) if claim_count else 0,
    }


def build_checks(metrics: dict[str, int], thresholds: QualityReviewThresholds) -> list[dict]:
    checks: list[dict] = []
    checks.append(
        check_result(
            "claim_presence",
            "Claim 完整性",
            metrics["claim_count"] > 0,
            "blocker",
            f"共识别 {metrics['claim_count']} 个 Claim。",
            "报告初稿必须包含可审核的 Claim。",
        )
    )
    checks.append(
        threshold_check(
            "citation_coverage",
            "引用覆盖率",
            metrics["citation_coverage_percent"],
            thresholds.min_citation_coverage_percent,
            "blocker",
            "引用覆盖率低于门槛时，报告不能进入人审修订。",
        )
    )
    checks.append(
        threshold_check(
            "direct_support",
            "直接支撑率",
            metrics["direct_support_percent"],
            thresholds.min_direct_support_percent,
            "warning",
            "直接支撑不足会降低报告可信度，需要补证或重写 Claim。",
        )
    )
    checks.append(
        max_threshold_check(
            "weak_support",
            "弱证据占比",
            metrics["weak_support_percent"],
            thresholds.max_weak_support_percent,
            "warning",
            "弱证据占比过高，需要人工复核或补充更强来源。",
        )
    )
    checks.append(
        check_result(
            "missing_evidence",
            "无证据 Claim",
            thresholds.allow_missing_evidence or metrics["missing_evidence_count"] == 0,
            "blocker",
            f"发现 {metrics['missing_evidence_count']} 条无证据引用。",
            "所有关键 Claim 都必须绑定 Evidence。",
        )
    )
    checks.append(
        check_result(
            "source_availability",
            "来源可复查",
            thresholds.allow_source_unavailable or metrics["source_unavailable_count"] == 0,
            "blocker",
            f"发现 {metrics['source_unavailable_count']} 条来源不可复查引用。",
            "引用必须能回跳到可复查来源或可靠快照。",
        )
    )
    checks.append(
        check_result(
            "section_evidence",
            "章节补证状态",
            metrics["section_needs_evidence_count"] == 0,
            "warning",
            f"发现 {metrics['section_needs_evidence_count']} 个章节仍标记为待补证。",
            "待补证章节需要补充来源或降低结论确定性。",
        )
    )
    return checks


def check_result(check_id: str, name: str, passed: bool, severity: str, detail: str, recommendation: str) -> dict:
    return {
        "check_id": check_id,
        "name": name,
        "status": "passed" if passed else "failed",
        "severity": severity,
        "detail": detail,
        "recommendation": recommendation,
    }


def threshold_check(check_id: str, name: str, value: int, threshold: int, severity: str, recommendation: str) -> dict:
    return {
        "check_id": check_id,
        "name": name,
        "status": "passed" if value >= threshold else "failed",
        "severity": severity,
        "value": value,
        "threshold": threshold,
        "detail": f"当前 {value}%，门槛 {threshold}%。",
        "recommendation": recommendation,
    }


def max_threshold_check(check_id: str, name: str, value: int, threshold: int, severity: str, recommendation: str) -> dict:
    status = "passed" if value <= threshold else "warning"
    return {
        "check_id": check_id,
        "name": name,
        "status": status,
        "severity": severity,
        "value": value,
        "threshold": threshold,
        "detail": f"当前 {value}%，上限 {threshold}%。",
        "recommendation": recommendation,
    }


def build_findings(traces: list[CitationTrace], draft: ReportDraft) -> list[dict]:
    findings: list[dict] = []
    for trace in traces:
        if trace.support_status == CitationSupportStatus.DIRECT_SUPPORT:
            continue
        severity = "blocker" if trace.support_status in {CitationSupportStatus.MISSING_EVIDENCE, CitationSupportStatus.SOURCE_UNAVAILABLE} else "warning"
        findings.append(
            {
                "finding_id": f"{trace.claim_id}:{trace.citation_label}",
                "severity": severity,
                "support_status": trace.support_status.value,
                "section_id": trace.section_id,
                "section_title": trace.section_title,
                "claim_id": trace.claim_id,
                "claim_text": trace.claim_text,
                "citation_label": trace.citation_label,
                "evidence_id": str(trace.evidence_id) if trace.evidence_id else None,
                "source_id": str(trace.source_id) if trace.source_id else None,
                "source_name": trace.source_name,
                "source_location": trace.source_location,
                "reason": trace.support_reason,
                "recommendation": recommendation_for_trace(trace),
            }
        )

    for section in draft.sections:
        if section.get("status") == "needs_evidence" or section.get("missing_evidence_note"):
            findings.append(
                {
                    "finding_id": f"{section.get('section_id', 'section')}:section_needs_evidence",
                    "severity": "warning",
                    "support_status": "section_needs_evidence",
                    "section_id": section.get("section_id"),
                    "section_title": section.get("title"),
                    "claim_id": None,
                    "claim_text": section.get("summary", ""),
                    "citation_label": None,
                    "evidence_id": None,
                    "source_id": None,
                    "source_name": None,
                    "source_location": None,
                    "reason": section.get("missing_evidence_note") or "章节仍标记为待补证。",
                    "recommendation": "补充章节级证据，或把章节结论降级为待验证假设。",
                }
            )
    return findings


def recommendation_for_trace(trace: CitationTrace) -> str:
    if trace.support_status == CitationSupportStatus.MISSING_EVIDENCE:
        return "为该 Claim 绑定 Evidence，或删除/降级该断言。"
    if trace.support_status == CitationSupportStatus.SOURCE_UNAVAILABLE:
        return "替换为可访问来源，或补充可复查快照。"
    if trace.support_status == CitationSupportStatus.WEAK_SUPPORT:
        return "补充高可信 Evidence，或人工确认该证据是否足以支撑 Claim。"
    return "保持引用链。"


def build_section_reviews(draft: ReportDraft, traces: list[CitationTrace]) -> list[dict]:
    traces_by_section: dict[str, list[CitationTrace]] = {}
    for trace in traces:
        traces_by_section.setdefault(trace.section_id, []).append(trace)

    reviews: list[dict] = []
    for section in draft.sections:
        section_id = str(section.get("section_id", ""))
        section_traces = traces_by_section.get(section_id, [])
        metrics = summarize_section_traces(section_traces)
        reviews.append(
            {
                "section_id": section_id,
                "section_title": section.get("title", ""),
                "status": section.get("status", "unknown"),
                "claim_count": metrics["claim_count"],
                "citation_count": len(section_traces),
                "direct_support_count": metrics["direct_support_count"],
                "weak_support_count": metrics["weak_support_count"],
                "missing_evidence_count": metrics["missing_evidence_count"],
                "source_unavailable_count": metrics["source_unavailable_count"],
                "needs_evidence_note": section.get("missing_evidence_note"),
            }
        )
    return reviews


def summarize_section_traces(traces: list[CitationTrace]) -> dict[str, int]:
    return {
        "claim_count": len({trace.claim_id for trace in traces}),
        "direct_support_count": sum(1 for trace in traces if trace.support_status == CitationSupportStatus.DIRECT_SUPPORT),
        "weak_support_count": sum(1 for trace in traces if trace.support_status == CitationSupportStatus.WEAK_SUPPORT),
        "missing_evidence_count": sum(1 for trace in traces if trace.support_status == CitationSupportStatus.MISSING_EVIDENCE),
        "source_unavailable_count": sum(1 for trace in traces if trace.support_status == CitationSupportStatus.SOURCE_UNAVAILABLE),
    }


def build_required_actions(checks: list[dict], findings: list[dict]) -> list[dict]:
    actions: list[dict] = []
    failed_checks = [check for check in checks if check["status"] in {"failed", "warning"}]
    for index, check in enumerate(failed_checks, start=1):
        actions.append(
            {
                "action_id": f"A{index}",
                "severity": check["severity"],
                "title": check["name"],
                "description": check["recommendation"],
                "related_check_id": check["check_id"],
            }
        )

    blocker_findings = [finding for finding in findings if finding["severity"] == "blocker"]
    if blocker_findings:
        actions.append(
            {
                "action_id": f"A{len(actions) + 1}",
                "severity": "blocker",
                "title": "处理阻断项",
                "description": f"优先修复 {len(blocker_findings)} 个无证据或来源不可复查问题。",
                "related_check_id": "blocking_findings",
            }
        )
    return actions


def calculate_quality_score(metrics: dict[str, int], thresholds: QualityReviewThresholds) -> int:
    score = 100
    score -= metrics["missing_evidence_count"] * 15
    score -= metrics["source_unavailable_count"] * 12
    score -= metrics["weak_support_count"] * 8
    score -= metrics["section_needs_evidence_count"] * 5
    score -= max(thresholds.min_citation_coverage_percent - metrics["citation_coverage_percent"], 0) // 2
    score -= max(thresholds.min_direct_support_percent - metrics["direct_support_percent"], 0) // 3
    score -= max(metrics["weak_support_percent"] - thresholds.max_weak_support_percent, 0) // 2
    return max(min(score, 100), 0)


def decide_review_status(*, blocker_count: int, warning_count: int, score: int, thresholds: QualityReviewThresholds) -> QualityReviewStatus:
    if blocker_count > 0:
        return QualityReviewStatus.BLOCKED
    if warning_count > 0 or score < thresholds.min_quality_score:
        return QualityReviewStatus.NEEDS_REVISION
    return QualityReviewStatus.PASSED


def decision_reason_for(status: QualityReviewStatus, score: int, blocker_count: int, warning_count: int) -> str:
    if status == QualityReviewStatus.PASSED:
        return f"质量门禁通过，综合评分 {score}。"
    if status == QualityReviewStatus.BLOCKED:
        return f"质量门禁阻断：发现 {blocker_count} 个阻断项、{warning_count} 个警告项，综合评分 {score}。"
    return f"需要修订：没有阻断项，但仍有 {warning_count} 个警告项或评分不足，综合评分 {score}。"


def update_review_pool_status(workspace, status: QualityReviewStatus) -> None:
    if workspace is None:
        return
    if status == QualityReviewStatus.PASSED:
        next_status = WorkspacePoolStatus.READY
    elif status == QualityReviewStatus.BLOCKED:
        next_status = WorkspacePoolStatus.BLOCKED
    else:
        next_status = WorkspacePoolStatus.ACTIVE
    workspace.review_record_status = next_status
    pool_statuses = dict(workspace.pool_statuses or {})
    pool_statuses["review"] = next_status.value
    workspace.pool_statuses = pool_statuses


def fingerprint_review_inputs(draft: ReportDraft, traces: list[CitationTrace], thresholds: QualityReviewThresholds) -> str:
    payload = {
        "draft_id": str(draft.draft_id),
        "draft_version": draft.version,
        "draft_updated_at": iso_or_none(draft.updated_at),
        "trace_ids": [str(trace.citation_id) for trace in traces],
        "trace_updated_at": [iso_or_none(trace.updated_at) for trace in traces],
        "trace_statuses": [(trace.claim_id, trace.citation_label, trace.support_status.value, trace.support_score) for trace in traces],
        "thresholds": thresholds.as_dict(),
    }
    return hashlib.sha256(repr(payload).encode("utf-8")).hexdigest()


def iso_or_none(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
