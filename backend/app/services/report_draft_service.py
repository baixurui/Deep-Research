from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.enums import EvidenceType, PlanStatus, ReportDraftStatus, WorkspaceArtifactStatus, WorkspaceInitStatus, WorkspacePoolStatus
from app.models.evidence import Evidence
from app.models.operation_log import OperationLog
from app.models.report_draft import ReportDraft
from app.models.research_plan import ResearchPlan
from app.models.research_task import ResearchTask
from app.models.workspace_artifact import WorkspaceArtifact
from app.services.agent_run_service import AgentRunService
from app.services.source_ingestion_service import resolve_storage_root

GENERATOR_VERSION = "rule_based_report_v1"


SECTION_TEMPLATE: tuple[dict, ...] = (
    {
        "section_id": "executive_summary",
        "title": "摘要与关键结论",
        "subjects": ("市场规模", "增长趋势", "竞争格局", "政策监管", "基础设施", "财务经营", "用户需求", "综合事实"),
        "min_evidence": 2,
    },
    {
        "section_id": "scope_method",
        "title": "研究范围与方法",
        "subjects": (),
        "min_evidence": 0,
    },
    {"section_id": "market_growth", "title": "市场规模与增长趋势", "subjects": ("市场规模", "增长趋势"), "min_evidence": 1},
    {"section_id": "competition", "title": "竞争格局与主要玩家", "subjects": ("竞争格局",), "min_evidence": 1},
    {"section_id": "policy", "title": "政策监管与合规边界", "subjects": ("政策监管",), "min_evidence": 1},
    {"section_id": "value_chain", "title": "产业链与基础设施", "subjects": ("基础设施",), "min_evidence": 1},
    {"section_id": "demand_business", "title": "用户需求与商业模式", "subjects": ("用户需求", "财务经营"), "min_evidence": 1},
    {
        "section_id": "risks",
        "title": "风险与不确定性",
        "subjects": ("政策监管", "竞争格局", "财务经营", "综合事实"),
        "min_evidence": 1,
    },
    {
        "section_id": "entry_opportunities",
        "title": "进入机会与后续补证清单",
        "subjects": ("市场规模", "增长趋势", "竞争格局", "用户需求", "基础设施"),
        "min_evidence": 2,
    },
)


@dataclass(frozen=True)
class ReportDraftGenerationSummary:
    task_id: UUID
    created: bool
    evidence_count: int
    sections_ready_count: int
    sections_needing_evidence_count: int
    chart_count: int
    draft: ReportDraft


class ReportDraftError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class ReportDraftService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_drafts(self, task_id: UUID) -> list[ReportDraft]:
        if self.session.get(ResearchTask, task_id) is None:
            raise ReportDraftError("未找到研究任务。", status_code=404)
        statement = select(ReportDraft).where(ReportDraft.task_id == task_id).order_by(desc(ReportDraft.version), desc(ReportDraft.created_at))
        return list(self.session.scalars(statement).all())

    def get_latest_draft(self, task_id: UUID) -> ReportDraft:
        if self.session.get(ResearchTask, task_id) is None:
            raise ReportDraftError("未找到研究任务。", status_code=404)
        draft = self._latest_draft(task_id)
        if draft is None:
            raise ReportDraftError("暂无报告初稿，请先生成。", status_code=404)
        return draft

    def get_draft(self, task_id: UUID, draft_id: UUID) -> ReportDraft:
        draft = self.session.get(ReportDraft, draft_id)
        if draft is None or draft.task_id != task_id:
            raise ReportDraftError("报告初稿不存在。", status_code=404)
        return draft

    def generate_draft(
        self,
        task_id: UUID,
        *,
        force: bool = False,
        created_by: str = "local-user",
        max_evidence_per_section: int = 5,
    ) -> ReportDraftGenerationSummary:
        task = self._get_ready_task(task_id)
        evidence = self._load_evidence(task_id)
        if not evidence:
            self._mark_draft_pool(task, WorkspacePoolStatus.BLOCKED)
            AgentRunService(self.session).record(
                task=task,
                agent_id="LeadWriter",
                input_summary=draft_generation_input_summary(
                    task_id=task_id,
                    force=force,
                    created_by=created_by,
                    max_evidence_per_section=max_evidence_per_section,
                ),
                output_summary={"action": "report_draft_generation", "evidence_count": 0},
                status="failed",
                failure_reason="证据池为空，无法生成报告初稿，请先抽取证据。",
            )
            self.session.commit()
            raise ReportDraftError("证据池为空，无法生成报告初稿，请先抽取证据。", status_code=409)

        evidence_fingerprint = fingerprint_evidence(evidence)
        latest = self._latest_draft(task_id)
        if latest is not None and not force and latest.draft_metadata.get("evidence_fingerprint") == evidence_fingerprint:
            AgentRunService(self.session).record(
                task=task,
                agent_id="LeadWriter",
                input_summary=draft_generation_input_summary(
                    task_id=task_id,
                    force=force,
                    created_by=created_by,
                    max_evidence_per_section=max_evidence_per_section,
                ),
                output_summary=draft_generation_output_summary(latest, created=False, evidence_count=len(evidence), chart_artifact_ids=[]),
                status="succeeded",
                handoff_to="CriticMaster",
            )
            self.session.commit()
            return self._summary(task_id, latest, created=False, evidence_count=len(evidence))

        version = self._next_version(task_id)
        draft_payload = build_report_draft(task, evidence, version=version, max_evidence_per_section=max_evidence_per_section)
        draft = ReportDraft(
            workspace=task.workspace,
            task=task,
            version=version,
            title=draft_payload["title"],
            status=draft_payload["status"],
            markdown=draft_payload["markdown"],
            sections=draft_payload["sections"],
            evidence_ids=draft_payload["evidence_ids"],
            chart_suggestions=draft_payload["chart_suggestions"],
            coverage=draft_payload["coverage"],
            draft_metadata={
                "generator_version": GENERATOR_VERSION,
                "evidence_fingerprint": evidence_fingerprint,
                "data_cutoff": draft_payload["data_cutoff"],
                "generated_at": utc_now_iso(),
                "created_by": created_by,
            },
            created_by=created_by,
        )
        self.session.add(draft)
        self.session.flush()

        markdown_path = self._write_markdown_file(task.task_id, draft.version, draft.markdown)
        draft.draft_metadata = {**draft.draft_metadata, "markdown_path": str(markdown_path)}
        report_artifact = self._write_report_artifact(task, draft, markdown_path)
        chart_artifacts = self._write_chart_artifacts(task, draft)
        self._update_chart_artifact_ids(draft, chart_artifacts)
        self._mark_draft_pool(task, WorkspacePoolStatus.ACTIVE)
        self._mark_chart_pool(task, WorkspacePoolStatus.ACTIVE if chart_artifacts else WorkspacePoolStatus.BLOCKED)
        self._write_operation_log(task, draft, created_by, report_artifact, chart_artifacts)
        AgentRunService(self.session).record(
            task=task,
            agent_id="LeadWriter",
            input_summary=draft_generation_input_summary(
                task_id=task_id,
                force=force,
                created_by=created_by,
                max_evidence_per_section=max_evidence_per_section,
            ),
            output_summary=draft_generation_output_summary(
                draft,
                created=True,
                evidence_count=len(evidence),
                chart_artifact_ids=[artifact.artifact_id for artifact in chart_artifacts],
            )
            | {"report_artifact_id": str(report_artifact.artifact_id)},
            status="succeeded",
            handoff_to="CriticMaster",
        )
        if chart_artifacts:
            AgentRunService(self.session).record(
                task=task,
                agent_id="CodeWizard",
                input_summary={"action": "chart_draft_generation", "draft_id": str(draft.draft_id), "draft_version": draft.version},
                output_summary={
                    "action": "chart_draft_generation",
                    "chart_count": len(chart_artifacts),
                    "chart_artifact_ids": [str(artifact.artifact_id) for artifact in chart_artifacts],
                    "chart_types": [artifact.artifact_metadata.get("chart_type") for artifact in chart_artifacts],
                },
                status="succeeded",
                handoff_to="CriticMaster",
            )
        self.session.commit()

        return self._summary(task_id, draft, created=True, evidence_count=len(evidence))

    def _get_ready_task(self, task_id: UUID) -> ResearchTask:
        task = self.session.get(ResearchTask, task_id)
        if task is None:
            raise ReportDraftError("未找到研究任务。", status_code=404)
        if task.workspace is None:
            raise ReportDraftError("共享工作区尚未初始化，请先确认研究计划。", status_code=409)
        if task.workspace.init_status != WorkspaceInitStatus.READY:
            raise ReportDraftError("共享工作区尚未就绪，请稍后重试或检查任务详情。", status_code=409)
        latest_plan = self.session.scalars(
            select(ResearchPlan).where(ResearchPlan.task_id == task.task_id).order_by(desc(ResearchPlan.created_at))
        ).first()
        if latest_plan is None or latest_plan.status != PlanStatus.CONFIRMED:
            raise ReportDraftError("研究计划尚未确认，不能生成报告初稿。", status_code=409)
        return task

    def _load_evidence(self, task_id: UUID) -> list[Evidence]:
        statement = select(Evidence).where(Evidence.task_id == task_id).order_by(desc(Evidence.confidence_score), Evidence.created_at)
        return list(self.session.scalars(statement).all())

    def _latest_draft(self, task_id: UUID) -> ReportDraft | None:
        return self.session.scalars(select(ReportDraft).where(ReportDraft.task_id == task_id).order_by(desc(ReportDraft.version))).first()

    def _next_version(self, task_id: UUID) -> int:
        latest_version = self.session.scalar(select(func.max(ReportDraft.version)).where(ReportDraft.task_id == task_id))
        return int(latest_version or 0) + 1

    def _write_markdown_file(self, task_id: UUID, version: int, markdown: str) -> Path:
        report_dir = resolve_storage_root() / "reports" / str(task_id)
        report_dir.mkdir(parents=True, exist_ok=True)
        path = report_dir / f"draft-v{version}.md"
        path.write_text(markdown, encoding="utf-8")
        return path

    def _write_report_artifact(self, task: ResearchTask, draft: ReportDraft, markdown_path: Path) -> WorkspaceArtifact:
        artifact = WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type="report_draft_markdown",
            owner_agent_id="LeadWriter",
            status=WorkspaceArtifactStatus.READY,
            artifact_metadata={
                "draft_id": str(draft.draft_id),
                "version": draft.version,
                "path": str(markdown_path),
                "title": draft.title,
                "status": draft.status.value,
                "evidence_ids": draft.evidence_ids,
                "coverage": draft.coverage,
            },
        )
        self.session.add(artifact)
        self.session.flush()
        return artifact

    def _write_chart_artifacts(self, task: ResearchTask, draft: ReportDraft) -> list[WorkspaceArtifact]:
        artifacts: list[WorkspaceArtifact] = []
        for suggestion in draft.chart_suggestions:
            artifact = WorkspaceArtifact(
                workspace=task.workspace,
                task=task,
                artifact_type="chart_draft",
                owner_agent_id="CodeWizard",
                status=WorkspaceArtifactStatus.DRAFT,
                artifact_metadata={
                    "draft_id": str(draft.draft_id),
                    "version": draft.version,
                    "chart_id": suggestion["chart_id"],
                    "chart_type": suggestion["chart_type"],
                    "title": suggestion["title"],
                    "description": suggestion["description"],
                    "evidence_ids": suggestion["evidence_ids"],
                    "unit": suggestion.get("unit"),
                    "region": suggestion.get("region"),
                    "time_range": suggestion.get("time_range"),
                },
            )
            self.session.add(artifact)
            artifacts.append(artifact)
        self.session.flush()
        return artifacts

    def _update_chart_artifact_ids(self, draft: ReportDraft, chart_artifacts: list[WorkspaceArtifact]) -> None:
        artifact_by_chart_id = {artifact.artifact_metadata.get("chart_id"): artifact for artifact in chart_artifacts}
        suggestions = []
        for suggestion in draft.chart_suggestions:
            artifact = artifact_by_chart_id.get(suggestion["chart_id"])
            suggestions.append({**suggestion, "artifact_id": str(artifact.artifact_id) if artifact else None})
        draft.chart_suggestions = suggestions

    def _mark_draft_pool(self, task: ResearchTask, status: WorkspacePoolStatus) -> None:
        if task.workspace is None:
            return
        task.workspace.draft_pool_status = status
        task.workspace.pool_statuses = {**task.workspace.pool_statuses, "draft": status.value}

    def _mark_chart_pool(self, task: ResearchTask, status: WorkspacePoolStatus) -> None:
        if task.workspace is None:
            return
        task.workspace.chart_pool_status = status
        task.workspace.pool_statuses = {**task.workspace.pool_statuses, "chart": status.value}

    def _write_operation_log(
        self,
        task: ResearchTask,
        draft: ReportDraft,
        actor_id: str,
        report_artifact: WorkspaceArtifact,
        chart_artifacts: list[WorkspaceArtifact],
    ) -> None:
        self.session.add(
            OperationLog(
                task=task,
                actor_id=actor_id,
                action="report_draft_generated",
                target_type="report_draft",
                target_id=str(draft.draft_id),
                details={
                    "version": draft.version,
                    "status": draft.status.value,
                    "report_artifact_id": str(report_artifact.artifact_id),
                    "chart_artifact_ids": [str(artifact.artifact_id) for artifact in chart_artifacts],
                    "evidence_count": draft.coverage.get("total_evidence_count"),
                    "coverage_percent": draft.coverage.get("coverage_percent"),
                    "generator_version": GENERATOR_VERSION,
                },
            )
        )

    def _summary(self, task_id: UUID, draft: ReportDraft, *, created: bool, evidence_count: int) -> ReportDraftGenerationSummary:
        return ReportDraftGenerationSummary(
            task_id=task_id,
            created=created,
            evidence_count=evidence_count,
            sections_ready_count=int(draft.coverage.get("sections_ready_count", 0)),
            sections_needing_evidence_count=int(draft.coverage.get("sections_needing_evidence_count", 0)),
            chart_count=len(draft.chart_suggestions),
            draft=draft,
        )


def draft_generation_input_summary(*, task_id: UUID, force: bool, created_by: str, max_evidence_per_section: int) -> dict:
    return {
        "action": "report_draft_generation",
        "task_id": str(task_id),
        "force": force,
        "created_by": created_by,
        "max_evidence_per_section": max_evidence_per_section,
    }


def draft_generation_output_summary(
    draft: ReportDraft,
    *,
    created: bool,
    evidence_count: int,
    chart_artifact_ids: list,
) -> dict:
    return {
        "action": "report_draft_generation",
        "created": created,
        "draft_id": str(draft.draft_id),
        "draft_version": draft.version,
        "draft_status": draft.status.value,
        "evidence_count": evidence_count,
        "section_count": len(draft.sections),
        "sections_ready_count": int(draft.coverage.get("sections_ready_count", 0)),
        "sections_needing_evidence_count": int(draft.coverage.get("sections_needing_evidence_count", 0)),
        "chart_count": len(draft.chart_suggestions),
        "chart_artifact_ids": [str(artifact_id) for artifact_id in chart_artifact_ids],
        "coverage_percent": draft.coverage.get("coverage_percent"),
        "generator_version": GENERATOR_VERSION,
    }


def build_report_draft(task: ResearchTask, evidence: list[Evidence], *, version: int, max_evidence_per_section: int) -> dict:
    evidence_aliases = {item.evidence_id: f"E{index}" for index, item in enumerate(evidence, start=1)}
    sections = build_sections(task, evidence, evidence_aliases, max_evidence_per_section)
    chart_suggestions = build_chart_suggestions(evidence)
    evidence_ids = sorted({str(evidence_id) for section in sections for evidence_id in section["evidence_ids"]})
    sections_ready_count = sum(1 for section in sections if section["status"] == "ready")
    sections_needing_evidence_count = sum(1 for section in sections if section["status"] == "needs_evidence")
    claim_count = sum(len(section["claims"]) for section in sections)
    supported_claim_count = sum(1 for section in sections for claim in section["claims"] if claim["evidence_ids"])
    coverage_percent = round((supported_claim_count / claim_count) * 100) if claim_count else 0
    data_cutoff = infer_data_cutoff(evidence)
    coverage = {
        "section_count": len(sections),
        "sections_ready_count": sections_ready_count,
        "sections_needing_evidence_count": sections_needing_evidence_count,
        "total_evidence_count": len(evidence),
        "used_evidence_count": len(evidence_ids),
        "claim_count": claim_count,
        "supported_claim_count": supported_claim_count,
        "coverage_percent": coverage_percent,
        "missing_sections": [section["title"] for section in sections if section["status"] == "needs_evidence"],
        "data_cutoff": data_cutoff,
    }
    status = ReportDraftStatus.READY if sections_needing_evidence_count == 0 else ReportDraftStatus.NEEDS_EVIDENCE
    title = f"{task.industry_name}行业进入研究报告初稿"
    markdown = render_markdown(task, title, version, data_cutoff, sections, evidence, evidence_aliases, chart_suggestions, coverage)
    return {
        "title": title,
        "status": status,
        "markdown": markdown,
        "sections": sections,
        "evidence_ids": evidence_ids,
        "chart_suggestions": chart_suggestions,
        "coverage": coverage,
        "data_cutoff": data_cutoff,
    }


def build_sections(task: ResearchTask, evidence: list[Evidence], evidence_aliases: dict[UUID, str], max_evidence_per_section: int) -> list[dict]:
    sections: list[dict] = []
    used_in_summary = sorted(evidence, key=lambda item: item.confidence_score, reverse=True)[:max_evidence_per_section]
    for template in SECTION_TEMPLATE:
        if template["section_id"] == "scope_method":
            section_evidence: list[Evidence] = []
        elif template["section_id"] == "executive_summary":
            section_evidence = used_in_summary
        else:
            subjects = set(template["subjects"])
            section_evidence = [item for item in evidence if item.subject in subjects][:max_evidence_per_section]

        min_evidence = int(template["min_evidence"])
        status = "ready" if len(section_evidence) >= min_evidence else "needs_evidence"
        claims = build_claims(template["section_id"], section_evidence, evidence_aliases)
        missing_note = None if status == "ready" else f"当前证据池不足以支撑“{template['title']}”，需要补充对应来源或人工判断。"
        sections.append(
            {
                "section_id": template["section_id"],
                "title": template["title"],
                "status": status,
                "summary": build_section_summary(task, template["section_id"], section_evidence, status),
                "evidence_ids": [str(item.evidence_id) for item in section_evidence],
                "claims": claims,
                "missing_evidence_note": missing_note,
            }
        )
    return sections


def build_claims(section_id: str, evidence: list[Evidence], evidence_aliases: dict[UUID, str]) -> list[dict]:
    claims: list[dict] = []
    for index, item in enumerate(evidence, start=1):
        claim_text = claim_from_evidence(item)
        claims.append(
            {
                "claim_id": f"{section_id}-C{index}",
                "claim_type": "fact" if item.evidence_type in {EvidenceType.METRIC, EvidenceType.TABLE_ROW} else "inference",
                "claim_text": f"{claim_text} [{evidence_aliases[item.evidence_id]}]",
                "confidence": min(item.confidence_score, 95),
                "status": "supported",
                "evidence_ids": [str(item.evidence_id)],
            }
        )
    if not claims and section_id == "scope_method":
        return claims
    if not claims:
        claims.append(
            {
                "claim_id": f"{section_id}-C1",
                "claim_type": "unknown",
                "claim_text": "当前证据不足，本章节暂不输出确定性结论。",
                "confidence": 0,
                "status": "needs_evidence",
                "evidence_ids": [],
            }
        )
    return claims


def claim_from_evidence(evidence: Evidence) -> str:
    prefix = f"{evidence.subject}方面"
    if evidence.value_text and evidence.metric_name:
        return f"{prefix}，{evidence.metric_name}为 {evidence.value_text}。"
    if evidence.value_text:
        return f"{prefix}，已有证据记录关键数值 {evidence.value_text}。"
    return trim_sentence(evidence.quote or evidence.evidence_text)


def build_section_summary(task: ResearchTask, section_id: str, evidence: list[Evidence], status: str) -> str:
    if section_id == "scope_method":
        return (
            f"本报告围绕{task.industry_name}，研究地区为{task.region}，时间范围为{task.time_range}。"
            "内容基于已接入来源和证据池生成，未被证据覆盖的判断会保留待补证提示。"
        )
    if status != "ready":
        return "本章节证据不足，暂保留结构和补证方向。"
    subjects = "、".join(sorted({item.subject for item in evidence}))
    return f"本章节依据 {len(evidence)} 条证据覆盖{subjects}等主题，结论仍需在后续质量门禁中复核。"


def build_chart_suggestions(evidence: list[Evidence]) -> list[dict]:
    metric_evidence = [item for item in evidence if item.numeric_value is not None]
    suggestions: list[dict] = []
    if metric_evidence:
        suggestions.append(chart_suggestion("metric_table", "table", "关键指标表", "整理证据池中的指标、数值、单位、地区和时间口径。", metric_evidence[:12]))
    years = {year for item in metric_evidence for year in re.findall(r"20\d{2}", item.time_range or item.evidence_text)}
    if len(years) >= 2 or len(metric_evidence) >= 3:
        suggestions.append(chart_suggestion("trend_chart", "line", "趋势图草稿", "根据多期或多指标数值生成趋势图草稿，后续需复核口径一致性。", metric_evidence[:8]))
    competition = [item for item in evidence if item.subject == "竞争格局"]
    if competition:
        suggestions.append(chart_suggestion("player_comparison", "bar", "玩家对比图草稿", "对竞争份额、集中度或主要玩家信息进行对比展示。", competition[:8]))
    chain = [item for item in evidence if item.subject in {"基础设施", "政策监管", "用户需求"}]
    if chain:
        suggestions.append(chart_suggestion("industry_chain", "network", "产业链与约束关系图草稿", "把基础设施、监管和需求侧证据组织为产业链关系草稿。", chain[:8]))
    return suggestions


def chart_suggestion(chart_id: str, chart_type: str, title: str, description: str, evidence: list[Evidence]) -> dict:
    return {
        "chart_id": chart_id,
        "chart_type": chart_type,
        "title": title,
        "status": "draft",
        "description": description,
        "evidence_ids": [str(item.evidence_id) for item in evidence],
        "unit": first_value(evidence, "unit"),
        "region": first_value(evidence, "region"),
        "time_range": first_value(evidence, "time_range"),
    }


def first_value(evidence: list[Evidence], field_name: str) -> str | None:
    for item in evidence:
        value = getattr(item, field_name)
        if value:
            return value
    return None


def render_markdown(
    task: ResearchTask,
    title: str,
    version: int,
    data_cutoff: str,
    sections: list[dict],
    evidence: list[Evidence],
    evidence_aliases: dict[UUID, str],
    chart_suggestions: list[dict],
    coverage: dict,
) -> str:
    lines = [
        f"# {title}",
        "",
        f"- 版本：v{version}",
        f"- 研究地区：{task.region}",
        f"- 时间范围：{task.time_range}",
        f"- 目标读者：{task.target_audience}",
        f"- 数据截止时间：{data_cutoff}",
        f"- 引用覆盖率：{coverage['coverage_percent']}%",
        "",
        "> 本文为系统生成的可审阅初稿，未覆盖证据的章节已标记待补证，不得直接作为对外发布稿。",
        "",
    ]
    for index, section in enumerate(sections, start=1):
        lines.extend([f"## {index}. {section['title']}", "", f"状态：{section_status_label(section['status'])}", "", section["summary"], ""])
        for claim in section["claims"]:
            lines.append(f"- {claim['claim_text']}")
        if section.get("missing_evidence_note"):
            lines.extend(["", f"待补证：{section['missing_evidence_note']}"])
        lines.append("")

    lines.extend(["## 基础图表草稿", ""])
    if chart_suggestions:
        for chart in chart_suggestions:
            lines.append(f"- {chart['title']}：{chart['description']}（绑定证据 {', '.join(chart['evidence_ids'])}）")
    else:
        lines.append("- 当前证据池没有形成可结构化图表的最低数据点。")

    lines.extend(["", "## 证据引用清单", ""])
    for item in evidence:
        alias = evidence_aliases[item.evidence_id]
        source_name = item.source.source_name if item.source else "未知来源"
        location = f"，位置：{item.source_location}" if item.source_location else ""
        lines.append(f"- [{alias}] {source_name}{location}：{trim_sentence(item.quote or item.evidence_text)}")
    return "\n".join(lines).strip() + "\n"


def section_status_label(status: str) -> str:
    return "可审阅" if status == "ready" else "待补证"


def trim_sentence(value: str, limit: int = 180) -> str:
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned if len(cleaned) <= limit else f"{cleaned[:limit]}..."


def infer_data_cutoff(evidence: list[Evidence]) -> str:
    years = sorted({year for item in evidence for year in re.findall(r"20\d{2}", " ".join([item.time_range or "", item.evidence_text]))})
    if years:
        return years[-1]
    latest_created_at = max((item.created_at for item in evidence if item.created_at), default=None)
    if latest_created_at:
        return latest_created_at.date().isoformat()
    return datetime.now(timezone.utc).date().isoformat()


def fingerprint_evidence(evidence: list[Evidence]) -> str:
    payload = "|".join(f"{item.evidence_id}:{item.fingerprint}:{item.updated_at}" for item in sorted(evidence, key=lambda item: str(item.evidence_id)))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
