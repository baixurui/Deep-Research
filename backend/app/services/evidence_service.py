from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session

from app.models.enums import (
    EvidenceStatus,
    EvidenceType,
    SourceStatus,
    WorkspaceArtifactStatus,
    WorkspaceInitStatus,
    WorkspacePoolStatus,
)
from app.models.evidence import Evidence
from app.models.operation_log import OperationLog
from app.models.research_task import ResearchTask
from app.models.source import Source
from app.models.workspace_artifact import WorkspaceArtifact
from app.services.agent_run_service import AgentRunService

MAX_EVIDENCE_PER_SOURCE = 30
EXTRACTOR_VERSION = "rule_based_v1"

NUMBER_PATTERN = re.compile(
    r"(?<![A-Za-z])(?P<number>\d+(?:,\d{3})*(?:\.\d+)?)\s*(?P<unit>万亿元|亿元|万元|个百分点|%|万台|万辆|亿台|亿辆|万人次|万人|GWh|MWh|kWh|万|亿|元|家|个|台|辆|吨)?(?![A-Za-z])",
    re.IGNORECASE,
)
YEAR_PATTERN = re.compile(r"20\d{2}")
TABLE_SEPARATOR_PATTERN = re.compile(r"^\s*\|?[\s:：\-|]+\|?\s*$")

SUBJECT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "市场规模": ("市场规模", "销售额", "收入", "产值", "规模", "交易额", "GMV"),
    "增长趋势": ("增长", "增速", "同比", "环比", "复合增长", "CAGR", "渗透率"),
    "竞争格局": ("份额", "集中度", "CR2", "CR3", "CR5", "头部", "竞争", "厂商", "企业"),
    "政策监管": ("政策", "补贴", "监管", "标准", "规划", "通知", "意见"),
    "基础设施": ("充电", "基础设施", "网点", "产能", "供应链", "渠道"),
    "财务经营": ("毛利", "利润", "营收", "成本", "价格", "ASP", "现金流"),
    "用户需求": ("用户", "消费者", "需求", "满意度", "复购", "意愿"),
}

METRIC_KEYWORDS: tuple[str, ...] = (
    "市场规模",
    "销售额",
    "收入",
    "产值",
    "销量",
    "产量",
    "渗透率",
    "增长率",
    "同比",
    "环比",
    "份额",
    "集中度",
    "价格",
    "毛利率",
    "利润",
    "充电桩",
)


@dataclass(frozen=True)
class EvidenceCandidate:
    evidence_type: EvidenceType
    subject: str
    evidence_text: str
    quote: str
    metric_name: str | None
    value_text: str | None
    numeric_value: float | None
    unit: str | None
    region: str | None
    time_range: str | None
    source_location: str
    confidence_score: int
    matched_keywords: list[str]
    fingerprint: str


@dataclass(frozen=True)
class EvidenceExtractionSummary:
    task_id: UUID
    evidence_count: int
    created_count: int
    skipped_count: int
    sources_scanned: int
    sources_without_text: int
    evidence: list[Evidence]


class EvidenceExtractionError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class EvidenceService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_evidence(
        self,
        task_id: UUID,
        *,
        source_id: UUID | None = None,
        status: EvidenceStatus | None = None,
        subject: str | None = None,
    ) -> list[Evidence]:
        if self.session.get(ResearchTask, task_id) is None:
            raise EvidenceExtractionError("未找到研究任务。", status_code=404)

        if source_id is not None:
            source = self.session.get(Source, source_id)
            if source is None or source.task_id != task_id:
                raise EvidenceExtractionError("来源不存在。", status_code=404)

        statement = select(Evidence).where(Evidence.task_id == task_id)
        if source_id is not None:
            statement = statement.where(Evidence.source_id == source_id)
        if status is not None:
            statement = statement.where(Evidence.status == status)
        if subject:
            statement = statement.where(Evidence.subject == subject)
        statement = statement.order_by(desc(Evidence.confidence_score), desc(Evidence.created_at))
        return list(self.session.scalars(statement).all())

    def list_source_evidence(self, task_id: UUID, source_id: UUID) -> list[Evidence]:
        source = self.session.get(Source, source_id)
        if source is None or source.task_id != task_id:
            raise EvidenceExtractionError("来源不存在。", status_code=404)
        return self.list_evidence(task_id, source_id=source_id)

    def extract_evidence(
        self,
        task_id: UUID,
        *,
        source_ids: list[UUID] | None = None,
        force: bool = False,
        created_by: str = "local-user",
    ) -> EvidenceExtractionSummary:
        task = self._get_ready_task(task_id)
        sources = self._select_ready_sources(task_id, source_ids)
        if not sources:
            AgentRunService(self.session).record(
                task=task,
                agent_id="DataAnalyst",
                input_summary=evidence_extraction_input_summary(task_id=task_id, source_ids=source_ids, force=force, created_by=created_by),
                output_summary={"action": "evidence_extraction", "ready_source_count": 0},
                status="failed",
                failure_reason="暂无可抽取证据的可用来源，请先接入资料。",
            )
            self.session.commit()
            raise EvidenceExtractionError("暂无可抽取证据的可用来源，请先接入资料。", status_code=409)

        selected_source_ids = [source.source_id for source in sources]
        if force:
            self.session.execute(delete(Evidence).where(Evidence.source_id.in_(selected_source_ids)))
            self.session.flush()

        existing_fingerprints = self._load_existing_fingerprints(selected_source_ids)
        created: list[Evidence] = []
        skipped_count = 0
        sources_without_text = 0

        for source in sources:
            parsed_text = self._read_parsed_text(source)
            if not parsed_text.strip():
                sources_without_text += 1
                continue

            candidates = extract_candidates(parsed_text, source=source, task=task)
            if not candidates:
                sources_without_text += 1
                continue

            source_fingerprints = existing_fingerprints.setdefault(source.source_id, set())
            for candidate in candidates:
                if candidate.fingerprint in source_fingerprints:
                    skipped_count += 1
                    continue
                evidence = Evidence(
                    workspace=task.workspace,
                    task=task,
                    source=source,
                    evidence_type=candidate.evidence_type,
                    subject=candidate.subject,
                    evidence_text=candidate.evidence_text,
                    quote=candidate.quote,
                    metric_name=candidate.metric_name,
                    value_text=candidate.value_text,
                    numeric_value=candidate.numeric_value,
                    unit=candidate.unit,
                    region=candidate.region,
                    time_range=candidate.time_range,
                    source_location=candidate.source_location,
                    confidence_score=candidate.confidence_score,
                    status=EvidenceStatus.EXTRACTED,
                    fingerprint=candidate.fingerprint,
                    evidence_metadata={
                        "extractor_version": EXTRACTOR_VERSION,
                        "matched_keywords": candidate.matched_keywords,
                        "source_name": source.source_name,
                        "extracted_at": utc_now_iso(),
                    },
                    created_by=created_by,
                )
                self.session.add(evidence)
                created.append(evidence)
                source_fingerprints.add(candidate.fingerprint)

        self.session.flush()
        self._update_evidence_pool(task, has_evidence=self._task_has_evidence(task_id))
        self._write_extraction_artifact(task, selected_source_ids, created, created_by, force, skipped_count, sources_without_text)
        self._write_operation_log(task, created_by, created, selected_source_ids, force, skipped_count, sources_without_text)
        AgentRunService(self.session).record(
            task=task,
            agent_id="DataAnalyst",
            input_summary=evidence_extraction_input_summary(task_id=task_id, source_ids=source_ids, force=force, created_by=created_by),
            output_summary={
                "action": "evidence_extraction",
                "extractor_version": EXTRACTOR_VERSION,
                "source_count": len(sources),
                "selected_source_ids": [str(source_id) for source_id in selected_source_ids],
                "created_count": len(created),
                "skipped_count": skipped_count,
                "sources_without_text": sources_without_text,
                "has_evidence": self._task_has_evidence(task_id),
            },
            status="succeeded",
            handoff_to="LeadWriter",
        )
        self.session.commit()

        evidence = self.list_evidence(task_id)
        return EvidenceExtractionSummary(
            task_id=task_id,
            evidence_count=len(evidence),
            created_count=len(created),
            skipped_count=skipped_count,
            sources_scanned=len(sources),
            sources_without_text=sources_without_text,
            evidence=evidence,
        )

    def _get_ready_task(self, task_id: UUID) -> ResearchTask:
        task = self.session.get(ResearchTask, task_id)
        if task is None:
            raise EvidenceExtractionError("未找到研究任务。", status_code=404)
        if task.workspace is None:
            raise EvidenceExtractionError("共享工作区尚未初始化，请先确认研究计划。", status_code=409)
        if task.workspace.init_status != WorkspaceInitStatus.READY:
            raise EvidenceExtractionError("共享工作区尚未就绪，请稍后重试或检查任务详情。", status_code=409)
        return task

    def _select_ready_sources(self, task_id: UUID, source_ids: list[UUID] | None) -> list[Source]:
        statement = select(Source).where(Source.task_id == task_id)
        if source_ids:
            requested_source_ids = set(source_ids)
            statement = statement.where(Source.source_id.in_(requested_source_ids))
        else:
            requested_source_ids = set()
        sources = list(self.session.scalars(statement.order_by(Source.created_at)).all())

        if requested_source_ids:
            found_source_ids = {source.source_id for source in sources}
            if missing_source_ids := requested_source_ids - found_source_ids:
                raise EvidenceExtractionError(f"来源不存在或不属于当前任务：{', '.join(str(source_id) for source_id in missing_source_ids)}", status_code=404)

        return [source for source in sources if source.status == SourceStatus.READY]

    def _load_existing_fingerprints(self, source_ids: list[UUID]) -> dict[UUID, set[str]]:
        existing: dict[UUID, set[str]] = {source_id: set() for source_id in source_ids}
        if not source_ids:
            return existing
        statement = select(Evidence.source_id, Evidence.fingerprint).where(Evidence.source_id.in_(source_ids))
        for source_id, fingerprint in self.session.execute(statement).all():
            existing.setdefault(source_id, set()).add(fingerprint)
        return existing

    def _read_parsed_text(self, source: Source) -> str:
        parsed_path = source.source_metadata.get("parsed_path")
        if not isinstance(parsed_path, str) or not parsed_path:
            parsed_path = self._find_parsed_artifact_path(source)
        if not parsed_path:
            return ""
        path = Path(parsed_path)
        if not path.exists() or not path.is_file():
            return ""
        return path.read_text(encoding="utf-8", errors="replace")

    def _find_parsed_artifact_path(self, source: Source) -> str | None:
        statement = select(WorkspaceArtifact).where(
            WorkspaceArtifact.task_id == source.task_id,
            WorkspaceArtifact.artifact_type == "parsed_document",
        )
        for artifact in self.session.scalars(statement).all():
            metadata = artifact.artifact_metadata
            if metadata.get("source_id") == str(source.source_id) and isinstance(metadata.get("path"), str):
                return metadata["path"]
        return None

    def _task_has_evidence(self, task_id: UUID) -> bool:
        return self.session.scalars(select(Evidence.evidence_id).where(Evidence.task_id == task_id).limit(1)).first() is not None

    def _update_evidence_pool(self, task: ResearchTask, *, has_evidence: bool) -> None:
        if task.workspace is None:
            return
        next_status = WorkspacePoolStatus.ACTIVE if has_evidence else WorkspacePoolStatus.BLOCKED
        task.workspace.evidence_pool_status = next_status
        task.workspace.pool_statuses = {**task.workspace.pool_statuses, "evidence": next_status.value}

    def _write_extraction_artifact(
        self,
        task: ResearchTask,
        source_ids: list[UUID],
        created: list[Evidence],
        created_by: str,
        force: bool,
        skipped_count: int,
        sources_without_text: int,
    ) -> None:
        if task.workspace is None:
            return
        self.session.add(
            WorkspaceArtifact(
                workspace=task.workspace,
                task=task,
                artifact_type="evidence_snapshot",
                owner_agent_id="DataAnalyst",
                status=WorkspaceArtifactStatus.READY,
                artifact_metadata={
                    "extractor_version": EXTRACTOR_VERSION,
                    "source_ids": [str(source_id) for source_id in source_ids],
                    "created_evidence_ids": [str(item.evidence_id) for item in created],
                    "created_count": len(created),
                    "skipped_count": skipped_count,
                    "sources_without_text": sources_without_text,
                    "force": force,
                    "created_by": created_by,
                },
            )
        )

    def _write_operation_log(
        self,
        task: ResearchTask,
        actor_id: str,
        created: list[Evidence],
        source_ids: list[UUID],
        force: bool,
        skipped_count: int,
        sources_without_text: int,
    ) -> None:
        self.session.add(
            OperationLog(
                task=task,
                actor_id=actor_id,
                action="evidence_extracted",
                target_type="evidence",
                target_id=str(task.task_id),
                details={
                    "source_ids": [str(source_id) for source_id in source_ids],
                    "created_count": len(created),
                    "skipped_count": skipped_count,
                    "sources_without_text": sources_without_text,
                    "force": force,
                    "extractor_version": EXTRACTOR_VERSION,
                },
            )
        )


def evidence_extraction_input_summary(*, task_id: UUID, source_ids: list[UUID] | None, force: bool, created_by: str) -> dict:
    return {
        "action": "evidence_extraction",
        "task_id": str(task_id),
        "source_ids": [str(source_id) for source_id in source_ids] if source_ids else None,
        "force": force,
        "created_by": created_by,
    }


def extract_candidates(parsed_text: str, *, source: Source, task: ResearchTask) -> list[EvidenceCandidate]:
    candidates: list[EvidenceCandidate] = []
    seen_fingerprints: set[str] = set()
    for text, location in iter_segments(parsed_text):
        matched_keywords = match_keywords(text)
        value_text, numeric_value, unit = extract_value(text)
        has_numeric_signal = value_text is not None
        is_table_row = "|" in text and has_numeric_signal

        if not matched_keywords and not has_numeric_signal:
            continue

        evidence_type = EvidenceType.TABLE_ROW if is_table_row else EvidenceType.METRIC if has_numeric_signal else EvidenceType.CLAIM
        subject = infer_subject(text, matched_keywords)
        fingerprint = fingerprint_for(source.source_id, text, subject)
        if fingerprint in seen_fingerprints:
            continue
        seen_fingerprints.add(fingerprint)

        candidates.append(
            EvidenceCandidate(
                evidence_type=evidence_type,
                subject=subject,
                evidence_text=text,
                quote=text[:1200],
                metric_name=infer_metric_name(text, matched_keywords) if has_numeric_signal else None,
                value_text=value_text,
                numeric_value=numeric_value,
                unit=unit,
                region=infer_region(text, task.region),
                time_range=infer_time_range(text, task.time_range),
                source_location=location,
                confidence_score=confidence_score(
                    text,
                    source=source,
                    has_numeric_signal=has_numeric_signal,
                    matched_keywords=matched_keywords,
                ),
                matched_keywords=matched_keywords,
                fingerprint=fingerprint,
            )
        )
        if len(candidates) >= MAX_EVIDENCE_PER_SOURCE:
            break
    return candidates


def iter_segments(parsed_text: str):
    for line_number, raw_line in enumerate(parsed_text.splitlines(), start=1):
        line = normalize_segment(raw_line)
        if not line or TABLE_SEPARATOR_PATTERN.match(line):
            continue
        if len(line) <= 420 or "|" in line:
            yield line, f"第 {line_number} 行"
            continue
        for index, sentence in enumerate(split_sentences(line), start=1):
            cleaned = normalize_segment(sentence)
            if cleaned:
                yield cleaned, f"第 {line_number} 行第 {index} 句"


def split_sentences(value: str) -> list[str]:
    parts = re.split(r"(?<=[。！？；;.!?])\s*", value)
    return [part for part in parts if part.strip()]


def normalize_segment(value: str) -> str:
    cleaned = re.sub(r"^\s{0,3}#{1,6}\s*", "", value)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip(" -*\t")


def match_keywords(text: str) -> list[str]:
    matched: list[str] = []
    for keywords in SUBJECT_KEYWORDS.values():
        for keyword in keywords:
            if keyword.lower() in text.lower() and keyword not in matched:
                matched.append(keyword)
    return matched


def extract_value(text: str) -> tuple[str | None, float | None, str | None]:
    for match in NUMBER_PATTERN.finditer(text):
        raw_number = match.group("number")
        raw_unit = match.group("unit")
        numeric_value = parse_float(raw_number)
        if numeric_value is None:
            continue
        if raw_unit is None and 1900 <= numeric_value <= 2099:
            continue
        return match.group(0).strip(), numeric_value, raw_unit
    return None, None, None


def parse_float(value: str) -> float | None:
    try:
        return float(value.replace(",", ""))
    except ValueError:
        return None


def infer_subject(text: str, matched_keywords: list[str]) -> str:
    for subject, keywords in SUBJECT_KEYWORDS.items():
        if any(keyword in matched_keywords or keyword.lower() in text.lower() for keyword in keywords):
            return subject
    return "综合事实"


def infer_metric_name(text: str, matched_keywords: list[str]) -> str | None:
    for keyword in METRIC_KEYWORDS:
        if keyword.lower() in text.lower() or keyword in matched_keywords:
            return keyword
    return matched_keywords[0] if matched_keywords else None


def infer_region(text: str, task_region: str) -> str | None:
    if task_region and task_region in text:
        return task_region
    if "中国" in text or "全国" in text:
        return "中国"
    return None


def infer_time_range(text: str, task_time_range: str) -> str | None:
    years = sorted(set(YEAR_PATTERN.findall(text)))
    if years:
        return "、".join(years)
    return task_time_range if task_time_range and task_time_range in text else None


def confidence_score(text: str, *, source: Source, has_numeric_signal: bool, matched_keywords: list[str]) -> int:
    score = 60
    if has_numeric_signal:
        score += 18
    if matched_keywords:
        score += min(12, len(matched_keywords) * 4)
    if source.tier.value in {"tier_1", "tier_2"}:
        score += 8
    if "|" in text:
        score += 4
    return min(score, 95)


def fingerprint_for(source_id: UUID, text: str, subject: str) -> str:
    normalized = re.sub(r"\s+", " ", text).strip().lower()
    return hashlib.sha256(f"{source_id}:{subject}:{normalized}".encode("utf-8")).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
