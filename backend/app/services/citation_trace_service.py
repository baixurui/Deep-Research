from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session

from app.models.citation_trace import CitationTrace
from app.models.enums import CitationSupportStatus, EvidenceStatus, SourceStatus, WorkspaceArtifactStatus, WorkspaceInitStatus
from app.models.evidence import Evidence
from app.models.operation_log import OperationLog
from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.source import Source
from app.models.workspace_artifact import WorkspaceArtifact
from app.services.agent_run_service import AgentRunService

TRACE_GENERATOR_VERSION = "rule_based_citation_trace_v1"
CITATION_MARKER_RE = re.compile(r"\[[Ee]\d+(?:\s*[,;，；、]\s*[Ee]?\d+)*\]|【[Ee]\d+(?:\s*[,;，；、]\s*[Ee]?\d+)*】")
MIN_TEXT_OVERLAP_CHARS = 12


@dataclass(frozen=True)
class CitationTraceGenerationSummary:
    task_id: UUID
    draft_id: UUID
    created: bool
    citation_count: int
    claim_count: int
    cited_claim_count: int
    direct_support_count: int
    weak_support_count: int
    missing_evidence_count: int
    source_unavailable_count: int
    citation_coverage_percent: int
    direct_support_percent: int
    traces: list[CitationTrace]


class CitationTraceError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class CitationTraceService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_traces(self, task_id: UUID, draft_id: UUID) -> list[CitationTrace]:
        self._get_task(task_id)
        self._get_draft(task_id, draft_id)
        return self._load_traces(draft_id)

    def get_latest_traces(self, task_id: UUID) -> CitationTraceGenerationSummary:
        self._get_task(task_id)
        draft = self._latest_draft(task_id)
        if draft is None:
            raise CitationTraceError("暂无报告初稿，请先生成。", status_code=404)
        traces = self._load_traces(draft.draft_id)
        if not traces:
            raise CitationTraceError("暂无引用溯源，请先生成。", status_code=404)
        return self._summary(task_id, draft.draft_id, traces, created=False)

    def trace_draft(self, task_id: UUID, draft_id: UUID, *, force: bool = False, created_by: str = "local-user") -> CitationTraceGenerationSummary:
        task = self._get_ready_task(task_id)
        draft = self._get_draft(task_id, draft_id)
        input_fingerprint = fingerprint_draft_inputs(draft)
        existing = self._load_traces(draft.draft_id)
        if existing and not force and all(item.trace_metadata.get("input_fingerprint") == input_fingerprint for item in existing):
            AgentRunService(self.session).record(
                task=task,
                agent_id="LeadWriter",
                input_summary=citation_trace_input_summary(task_id=task_id, draft_id=draft_id, force=force, created_by=created_by),
                output_summary=citation_trace_output_summary(draft_id=draft.draft_id, traces=existing, created=False, artifact_id=None),
                status="succeeded",
                handoff_to="CriticMaster",
            )
            self.session.commit()
            return self._summary(task_id, draft.draft_id, existing, created=False)

        if existing:
            self.session.execute(delete(CitationTrace).where(CitationTrace.draft_id == draft.draft_id))
            self.session.flush()

        traces = build_citation_traces(
            task=task,
            draft=draft,
            evidence_by_id=self._load_evidence(draft),
            created_by=created_by,
            input_fingerprint=input_fingerprint,
        )
        for trace in traces:
            self.session.add(trace)
        self.session.flush()

        artifact = self._write_trace_artifact(task, draft, traces, created_by, input_fingerprint)
        self._write_operation_log(task, draft, traces, created_by, artifact)
        AgentRunService(self.session).record(
            task=task,
            agent_id="LeadWriter",
            input_summary=citation_trace_input_summary(task_id=task_id, draft_id=draft_id, force=force, created_by=created_by),
            output_summary=citation_trace_output_summary(draft_id=draft.draft_id, traces=traces, created=True, artifact_id=artifact.artifact_id),
            status="succeeded",
            handoff_to="CriticMaster",
        )
        self.session.commit()

        return self._summary(task_id, draft.draft_id, traces, created=True)

    def _get_task(self, task_id: UUID) -> ResearchTask:
        task = self.session.get(ResearchTask, task_id)
        if task is None:
            raise CitationTraceError("未找到研究任务。", status_code=404)
        return task

    def _get_ready_task(self, task_id: UUID) -> ResearchTask:
        task = self._get_task(task_id)
        if task.workspace is None:
            raise CitationTraceError("共享工作区尚未初始化，请先确认研究计划。", status_code=409)
        if task.workspace.init_status != WorkspaceInitStatus.READY:
            raise CitationTraceError("共享工作区尚未就绪，请稍后重试或检查任务详情。", status_code=409)
        return task

    def _get_draft(self, task_id: UUID, draft_id: UUID) -> ReportDraft:
        draft = self.session.get(ReportDraft, draft_id)
        if draft is None or draft.task_id != task_id:
            raise CitationTraceError("报告初稿不存在。", status_code=404)
        return draft

    def _latest_draft(self, task_id: UUID) -> ReportDraft | None:
        return self.session.scalars(select(ReportDraft).where(ReportDraft.task_id == task_id).order_by(desc(ReportDraft.version))).first()

    def _load_traces(self, draft_id: UUID) -> list[CitationTrace]:
        return list(
            self.session.scalars(
                select(CitationTrace).where(CitationTrace.draft_id == draft_id).order_by(CitationTrace.sort_order, CitationTrace.citation_label)
            ).all()
        )

    def _load_evidence(self, draft: ReportDraft) -> dict[str, Evidence]:
        evidence_ids = set()
        for section in draft.sections:
            for claim in section.get("claims", []):
                evidence_ids.update(str(evidence_id) for evidence_id in claim.get("evidence_ids", []))
        if not evidence_ids:
            return {}
        statement = select(Evidence).where(Evidence.task_id == draft.task_id, Evidence.evidence_id.in_([UUID(evidence_id) for evidence_id in evidence_ids]))
        return {str(item.evidence_id): item for item in self.session.scalars(statement).all()}

    def _write_trace_artifact(
        self,
        task: ResearchTask,
        draft: ReportDraft,
        traces: list[CitationTrace],
        created_by: str,
        input_fingerprint: str,
    ) -> WorkspaceArtifact:
        artifact = WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type="citation_trace_snapshot",
            owner_agent_id="LeadWriter",
            status=WorkspaceArtifactStatus.READY,
            artifact_metadata={
                "draft_id": str(draft.draft_id),
                "draft_version": draft.version,
                "trace_count": len(traces),
                "input_fingerprint": input_fingerprint,
                "generator_version": TRACE_GENERATOR_VERSION,
                "created_by": created_by,
                "citation_ids": [str(trace.citation_id) for trace in traces],
            },
        )
        self.session.add(artifact)
        self.session.flush()
        return artifact

    def _write_operation_log(
        self,
        task: ResearchTask,
        draft: ReportDraft,
        traces: list[CitationTrace],
        actor_id: str,
        artifact: WorkspaceArtifact,
    ) -> None:
        summary = summarize_traces(traces)
        self.session.add(
            OperationLog(
                task=task,
                actor_id=actor_id,
                action="citation_traces_generated",
                target_type="report_draft",
                target_id=str(draft.draft_id),
                details={
                    "artifact_id": str(artifact.artifact_id),
                    "draft_version": draft.version,
                    "citation_count": summary["citation_count"],
                    "claim_count": summary["claim_count"],
                    "citation_coverage_percent": summary["citation_coverage_percent"],
                    "direct_support_percent": summary["direct_support_percent"],
                    "generator_version": TRACE_GENERATOR_VERSION,
                },
            )
        )

    def _summary(self, task_id: UUID, draft_id: UUID, traces: list[CitationTrace], *, created: bool) -> CitationTraceGenerationSummary:
        summary = summarize_traces(traces)
        return CitationTraceGenerationSummary(
            task_id=task_id,
            draft_id=draft_id,
            created=created,
            citation_count=summary["citation_count"],
            claim_count=summary["claim_count"],
            cited_claim_count=summary["cited_claim_count"],
            direct_support_count=summary["direct_support_count"],
            weak_support_count=summary["weak_support_count"],
            missing_evidence_count=summary["missing_evidence_count"],
            source_unavailable_count=summary["source_unavailable_count"],
            citation_coverage_percent=summary["citation_coverage_percent"],
            direct_support_percent=summary["direct_support_percent"],
            traces=traces,
        )


def citation_trace_input_summary(*, task_id: UUID, draft_id: UUID, force: bool, created_by: str) -> dict:
    return {
        "action": "citation_trace_generation",
        "task_id": str(task_id),
        "draft_id": str(draft_id),
        "force": force,
        "created_by": created_by,
    }


def citation_trace_output_summary(*, draft_id: UUID, traces: list[CitationTrace], created: bool, artifact_id: UUID | None) -> dict:
    summary = summarize_traces(traces)
    return {
        "action": "citation_trace_generation",
        "created": created,
        "draft_id": str(draft_id),
        "artifact_id": str(artifact_id) if artifact_id else None,
        "citation_count": summary["citation_count"],
        "claim_count": summary["claim_count"],
        "citation_coverage_percent": summary["citation_coverage_percent"],
        "direct_support_percent": summary["direct_support_percent"],
        "weak_support_count": summary["weak_support_count"],
        "missing_evidence_count": summary["missing_evidence_count"],
        "source_unavailable_count": summary["source_unavailable_count"],
        "generator_version": TRACE_GENERATOR_VERSION,
    }


def build_citation_traces(
    *,
    task: ResearchTask,
    draft: ReportDraft,
    evidence_by_id: dict[str, Evidence],
    created_by: str,
    input_fingerprint: str,
) -> list[CitationTrace]:
    traces: list[CitationTrace] = []
    sort_order = 0
    for section in draft.sections:
        claims = section.get("claims", [])
        for claim in claims:
            evidence_ids = [str(evidence_id) for evidence_id in claim.get("evidence_ids", [])]
            if should_skip_citation_claim(section, claim, evidence_ids):
                continue
            if not evidence_ids:
                sort_order += 1
                traces.append(
                    missing_evidence_trace(
                        task=task,
                        draft=draft,
                        section=section,
                        claim=claim,
                        sort_order=sort_order,
                        created_by=created_by,
                        input_fingerprint=input_fingerprint,
                    )
                )
                continue
            for citation_index, evidence_id in enumerate(evidence_ids, start=1):
                sort_order += 1
                evidence = evidence_by_id.get(evidence_id)
                traces.append(
                    evidence_trace(
                        task=task,
                        draft=draft,
                        section=section,
                        claim=claim,
                        evidence_id=evidence_id,
                        evidence=evidence,
                        citation_index=citation_index,
                        sort_order=sort_order,
                        created_by=created_by,
                        input_fingerprint=input_fingerprint,
                    )
                )
    return traces


def should_skip_citation_claim(section: dict, claim: dict, evidence_ids: list[str]) -> bool:
    if evidence_ids:
        return False
    if str(section.get("section_id", "")) != "scope_method":
        return False
    return is_non_evidentiary_placeholder_claim(claim)


def is_non_evidentiary_placeholder_claim(claim: dict) -> bool:
    claim_type = str(claim.get("claim_type", "")).lower()
    status = str(claim.get("status", "")).lower()
    if claim_type not in {"unknown", "method", "scope_method"} or status != "needs_evidence":
        return False
    return is_placeholder_claim_text(str(claim.get("claim_text", "")))


def is_placeholder_claim_text(value: str) -> bool:
    normalized = normalize_for_overlap(value)
    return (
        "\u8bc1\u636e\u4e0d\u8db3" in normalized
        and ("\u4e0d\u8f93\u51fa\u786e\u5b9a\u6027\u7ed3\u8bba" in normalized or "\u6682\u4e0d\u8f93\u51fa" in normalized)
    )


def missing_evidence_trace(
    *,
    task: ResearchTask,
    draft: ReportDraft,
    section: dict,
    claim: dict,
    sort_order: int,
    created_by: str,
    input_fingerprint: str,
) -> CitationTrace:
    return CitationTrace(
        workspace=task.workspace,
        task=task,
        draft=draft,
        citation_key=f"{claim.get('claim_id', 'claim')}::missing",
        citation_label=f"R{sort_order}",
        section_id=str(section.get("section_id", "")),
        section_title=str(section.get("title", "")),
        claim_id=str(claim.get("claim_id", "")),
        claim_type=str(claim.get("claim_type", "unknown")),
        claim_text=str(claim.get("claim_text", "")),
        claim_status=str(claim.get("status", "needs_evidence")),
        support_status=CitationSupportStatus.MISSING_EVIDENCE,
        support_score=0,
        support_reason="该 Claim 未绑定 Evidence，后续质量门禁应按无证据断言处理。",
        quote_excerpt=None,
        source_location=None,
        source_name=None,
        source_url=None,
        source_snapshot={},
        evidence_snapshot={},
        trace_metadata=trace_metadata(input_fingerprint),
        sort_order=sort_order,
        created_by=created_by,
    )


def evidence_trace(
    *,
    task: ResearchTask,
    draft: ReportDraft,
    section: dict,
    claim: dict,
    evidence_id: str,
    evidence: Evidence | None,
    citation_index: int,
    sort_order: int,
    created_by: str,
    input_fingerprint: str,
) -> CitationTrace:
    if evidence is None:
        return CitationTrace(
            workspace=task.workspace,
            task=task,
            draft=draft,
            citation_key=f"{claim.get('claim_id', 'claim')}::{evidence_id}",
            citation_label=f"R{sort_order}.{citation_index}",
            section_id=str(section.get("section_id", "")),
            section_title=str(section.get("title", "")),
            claim_id=str(claim.get("claim_id", "")),
            claim_type=str(claim.get("claim_type", "unknown")),
            claim_text=str(claim.get("claim_text", "")),
            claim_status=str(claim.get("status", "supported")),
            support_status=CitationSupportStatus.SOURCE_UNAVAILABLE,
            support_score=10,
            support_reason="草稿绑定的 Evidence 已不可用，保留草稿中的历史证据 ID 供人工排查。",
            quote_excerpt=None,
            source_location=None,
            source_name=None,
            source_url=None,
            source_snapshot={},
            evidence_snapshot={"missing_evidence_id": evidence_id},
            trace_metadata=trace_metadata(input_fingerprint),
            sort_order=sort_order,
            created_by=created_by,
        )

    source = evidence.source
    support_status, support_score, support_reason = classify_support(claim_text=str(claim.get("claim_text", "")), evidence=evidence, source=source)
    return CitationTrace(
        workspace=task.workspace,
        task=task,
        draft=draft,
        evidence=evidence,
        source=source,
        citation_key=f"{claim.get('claim_id', 'claim')}::{evidence.evidence_id}",
        citation_label=f"R{sort_order}.{citation_index}",
        section_id=str(section.get("section_id", "")),
        section_title=str(section.get("title", "")),
        claim_id=str(claim.get("claim_id", "")),
        claim_type=str(claim.get("claim_type", "unknown")),
        claim_text=str(claim.get("claim_text", "")),
        claim_status=str(claim.get("status", "supported")),
        support_status=support_status,
        support_score=support_score,
        support_reason=support_reason,
        quote_excerpt=trim_sentence(evidence.quote or evidence.evidence_text, limit=260),
        source_location=evidence.source_location,
        source_name=source.source_name if source else None,
        source_url=source.source_url if source else None,
        source_snapshot=source_snapshot(source),
        evidence_snapshot=evidence_snapshot(evidence),
        trace_metadata=trace_metadata(input_fingerprint),
        sort_order=sort_order,
        created_by=created_by,
    )


def classify_support(*, claim_text: str, evidence: Evidence, source: Source | None) -> tuple[CitationSupportStatus, int, str]:
    if source is None or source.status != SourceStatus.READY:
        return CitationSupportStatus.SOURCE_UNAVAILABLE, 20, "来源当前不可复查，需使用历史快照或补充可访问来源。"
    if evidence.status == EvidenceStatus.REJECTED:
        return CitationSupportStatus.WEAK_SUPPORT, 20, "Evidence 已被标记为驳回，不能直接支撑该 Claim。"
    if evidence.status == EvidenceStatus.NEEDS_REVIEW:
        return CitationSupportStatus.WEAK_SUPPORT, min(evidence.confidence_score, 60), "Evidence 仍需复核，暂按弱证据处理。"
    if evidence.confidence_score < 70:
        return CitationSupportStatus.WEAK_SUPPORT, evidence.confidence_score, "Evidence 可信度低于 70，需要补充或人工复核。"
    if not evidence_directly_overlaps_claim(claim_text, evidence):
        return CitationSupportStatus.WEAK_SUPPORT, min(evidence.confidence_score, 65), "Claim 与 Evidence 的主题或关键数值重合度不足，需要人工确认是否直接支撑。"
    return CitationSupportStatus.DIRECT_SUPPORT, min(evidence.confidence_score + 5, 95), "Evidence 的主题、片段和来源位置可直接支撑该 Claim。"


def evidence_directly_overlaps_claim(claim_text: str, evidence: Evidence) -> bool:
    claim_norm = normalize_for_overlap(strip_citation_markers(claim_text))
    evidence_text_norm = normalize_for_overlap(strip_citation_markers(" ".join([evidence.evidence_text or "", evidence.quote or ""])))
    if has_significant_text_overlap(claim_norm, evidence_text_norm):
        return True

    evidence_context = normalize_for_overlap(
        " ".join(
            [
                evidence.evidence_text or "",
                evidence.quote or "",
                evidence.subject or "",
                evidence.metric_name or "",
                evidence.value_text or "",
                evidence.region or "",
                evidence.time_range or "",
            ]
        )
    )
    tokens = [evidence.subject, evidence.metric_name, evidence.value_text, evidence.region, evidence.time_range]
    meaningful_tokens = [normalize_for_overlap(token) for token in tokens if token]
    if any(token and token in claim_norm and token in evidence_context for token in meaningful_tokens):
        return True
    claim_numbers = set(re.findall(r"\d+(?:\.\d+)?", claim_text))
    evidence_numbers = set(re.findall(r"\d+(?:\.\d+)?", " ".join([evidence.evidence_text or "", evidence.quote or "", evidence.value_text or ""])))
    return bool(claim_numbers & evidence_numbers)


def strip_citation_markers(value: str) -> str:
    return CITATION_MARKER_RE.sub("", value or "")


def has_significant_text_overlap(claim_norm: str, evidence_norm: str) -> bool:
    if len(claim_norm) < MIN_TEXT_OVERLAP_CHARS or len(evidence_norm) < MIN_TEXT_OVERLAP_CHARS:
        return False
    shorter, longer = sorted((claim_norm, evidence_norm), key=len)
    if shorter in longer:
        return True
    window_size = min(24, len(shorter))
    if window_size < MIN_TEXT_OVERLAP_CHARS:
        return False
    stride = max(1, window_size // 3)
    return any(shorter[index : index + window_size] in longer for index in range(0, len(shorter) - window_size + 1, stride))


def normalize_for_overlap(value: str) -> str:
    return re.sub(r"[\s\[\]（）()。，,、；;：:!！?？\"'“”‘’《》<>-]+", "", value or "").lower()


def source_snapshot(source: Source | None) -> dict:
    if source is None:
        return {}
    return {
        "source_id": str(source.source_id),
        "source_name": source.source_name,
        "source_type": source.source_type.value,
        "source_url": source.source_url,
        "normalized_url": source.normalized_url,
        "publisher": source.publisher,
        "published_at": iso_or_none(source.published_at),
        "collected_at": iso_or_none(source.collected_at),
        "latest_collected_at": iso_or_none(source.latest_collected_at),
        "license_status": source.license_status.value,
        "access_method": source.access_method.value,
        "tier": source.tier.value,
        "status": source.status.value,
        "failure_reason": source.failure_reason,
        "checksum": source.checksum,
        "metadata": source.source_metadata,
    }


def evidence_snapshot(evidence: Evidence) -> dict:
    return {
        "evidence_id": str(evidence.evidence_id),
        "evidence_type": evidence.evidence_type.value,
        "subject": evidence.subject,
        "evidence_text": evidence.evidence_text,
        "quote": evidence.quote,
        "metric_name": evidence.metric_name,
        "value_text": evidence.value_text,
        "numeric_value": evidence.numeric_value,
        "unit": evidence.unit,
        "region": evidence.region,
        "time_range": evidence.time_range,
        "source_location": evidence.source_location,
        "confidence_score": evidence.confidence_score,
        "status": evidence.status.value,
        "fingerprint": evidence.fingerprint,
        "metadata": evidence.evidence_metadata,
    }


def trace_metadata(input_fingerprint: str) -> dict:
    return {
        "generator_version": TRACE_GENERATOR_VERSION,
        "input_fingerprint": input_fingerprint,
        "generated_at": utc_now_iso(),
    }


def summarize_traces(traces: list[CitationTrace]) -> dict[str, int]:
    claim_ids = {trace.claim_id for trace in traces}
    cited_claim_ids = {trace.claim_id for trace in traces if trace.support_status != CitationSupportStatus.MISSING_EVIDENCE}
    direct_claim_ids = {trace.claim_id for trace in traces if trace.support_status == CitationSupportStatus.DIRECT_SUPPORT}
    claim_count = len(claim_ids)
    direct_support_count = sum(1 for trace in traces if trace.support_status == CitationSupportStatus.DIRECT_SUPPORT)
    weak_support_count = sum(1 for trace in traces if trace.support_status == CitationSupportStatus.WEAK_SUPPORT)
    missing_evidence_count = sum(1 for trace in traces if trace.support_status == CitationSupportStatus.MISSING_EVIDENCE)
    source_unavailable_count = sum(1 for trace in traces if trace.support_status == CitationSupportStatus.SOURCE_UNAVAILABLE)
    return {
        "citation_count": len(traces),
        "claim_count": claim_count,
        "cited_claim_count": len(cited_claim_ids),
        "direct_support_count": direct_support_count,
        "weak_support_count": weak_support_count,
        "missing_evidence_count": missing_evidence_count,
        "source_unavailable_count": source_unavailable_count,
        "citation_coverage_percent": round((len(cited_claim_ids) / claim_count) * 100) if claim_count else 0,
        "direct_support_percent": round((len(direct_claim_ids) / claim_count) * 100) if claim_count else 0,
    }


def fingerprint_draft_inputs(draft: ReportDraft) -> str:
    payload = {
        "draft_id": str(draft.draft_id),
        "version": draft.version,
        "updated_at": iso_or_none(draft.updated_at),
        "sections": draft.sections,
        "evidence_ids": draft.evidence_ids,
        "evidence_fingerprint": draft.draft_metadata.get("evidence_fingerprint"),
    }
    return hashlib.sha256(repr(payload).encode("utf-8")).hexdigest()


def trim_sentence(value: str, limit: int = 180) -> str:
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned if len(cleaned) <= limit else f"{cleaned[:limit]}..."


def iso_or_none(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
