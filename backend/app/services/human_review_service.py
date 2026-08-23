from __future__ import annotations

import difflib
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.enums import (
    HumanReviewRevisionMode,
    HumanReviewStatus,
    ReportDraftStatus,
    WorkspaceArtifactStatus,
    WorkspaceInitStatus,
    WorkspacePoolStatus,
)
from app.models.evidence import Evidence
from app.models.human_review import HumanReview
from app.models.operation_log import OperationLog
from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.review_record import ReviewRecord
from app.models.workspace_artifact import WorkspaceArtifact
from app.services.report_template_catalog import get_report_template
from app.services.report_draft_service import chart_artifact_metadata, chart_asset_url, render_markdown, strip_chart_asset_fields, trim_sentence, write_chart_asset_files
from app.services.source_ingestion_service import resolve_storage_root

HUMAN_REVIEW_GENERATOR_VERSION = "rule_based_human_review_revision_v1"
BLOCKING_SUPPORT_STATUSES = {"missing_evidence", "source_unavailable"}


@dataclass(frozen=True)
class HumanReviewRevisionSummary:
    task_id: UUID
    source_draft_id: UUID
    result_draft_id: UUID
    created: bool
    revision: HumanReview
    draft: ReportDraft


class HumanReviewError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class HumanReviewService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_reviews(self, task_id: UUID, draft_id: UUID) -> list[HumanReview]:
        self._get_task(task_id)
        self._get_draft(task_id, draft_id)
        statement = (
            select(HumanReview)
            .where(HumanReview.task_id == task_id, HumanReview.source_draft_id == draft_id)
            .order_by(desc(HumanReview.created_at), desc(HumanReview.updated_at))
        )
        return list(self.session.scalars(statement).all())

    def get_latest_review(self, task_id: UUID) -> HumanReviewRevisionSummary:
        self._get_task(task_id)
        revision = self.session.scalars(
            select(HumanReview).where(HumanReview.task_id == task_id).order_by(desc(HumanReview.created_at), desc(HumanReview.updated_at))
        ).first()
        if revision is None:
            raise HumanReviewError("暂无人审修订记录，请先提交修订。", status_code=404)
        if revision.result_draft is None:
            raise HumanReviewError("最近的人审修订尚未生成结果草稿。", status_code=409)
        return HumanReviewRevisionSummary(
            task_id=task_id,
            source_draft_id=revision.source_draft_id,
            result_draft_id=revision.result_draft.draft_id,
            created=False,
            revision=revision,
            draft=revision.result_draft,
        )

    def apply_revision(
        self,
        task_id: UUID,
        draft_id: UUID,
        *,
        reviewer_id: str,
        revision_mode: HumanReviewRevisionMode,
        instruction: str,
        section_id: str | None = None,
        quality_review_id: UUID | None = None,
        replacement_summary: str | None = None,
        replacement_claims: list[dict] | None = None,
        clear_missing_evidence_note: bool = True,
        created_by: str = "local-user",
    ) -> HumanReviewRevisionSummary:
        task = self._get_ready_task(task_id)
        source_draft = self._get_draft(task_id, draft_id)
        if source_draft.draft_metadata.get("report_template"):
            task.report_template = get_report_template(source_draft.draft_metadata.get("report_template")).key
        quality_review = self._resolve_quality_review(task_id, source_draft.draft_id, quality_review_id)
        selected_section = self._resolve_section(source_draft, section_id, quality_review)
        original_section = deepcopy(selected_section)
        findings = relevant_findings(quality_review, str(selected_section.get("section_id", ""))) if quality_review else []

        revised_section, revision_notes = build_revised_section(
            section=selected_section,
            findings=findings,
            revision_mode=revision_mode,
            instruction=instruction,
            replacement_summary=replacement_summary,
            replacement_claims=replacement_claims,
            clear_missing_evidence_note=clear_missing_evidence_note,
        )
        revised_sections = replace_section(source_draft.sections, str(selected_section["section_id"]), revised_section)
        evidence_ids = collect_section_evidence_ids(revised_sections)
        evidence = self._load_evidence_in_order(task_id, evidence_ids, source_draft.evidence_ids)
        evidence_aliases = {item.evidence_id: f"E{index}" for index, item in enumerate(evidence, start=1)}
        coverage = rebuild_coverage(source_draft.coverage, revised_sections, evidence_ids)
        version = self._next_draft_version(task_id)
        data_cutoff = str(coverage.get("data_cutoff") or source_draft.draft_metadata.get("data_cutoff") or datetime.now(timezone.utc).date().isoformat())
        chart_suggestions = clone_chart_suggestions(source_draft.chart_suggestions)
        markdown = render_markdown(task, source_draft.title, version, data_cutoff, revised_sections, evidence, evidence_aliases, chart_suggestions, coverage)
        markdown_patch = build_markdown_patch(source_draft.markdown, markdown)
        change_summary = build_change_summary(
            section_title=str(original_section.get("title", "")),
            revision_notes=revision_notes,
            quality_review=quality_review,
            instruction=instruction,
        )

        revision = HumanReview(
            workspace=task.workspace,
            task=task,
            source_draft=source_draft,
            quality_review=quality_review,
            status=HumanReviewStatus.APPLIED,
            revision_mode=revision_mode,
            reviewer_id=reviewer_id,
            section_id=str(revised_section["section_id"]),
            instruction=instruction,
            original_section_snapshot=original_section,
            revised_section_snapshot=revised_section,
            required_actions_snapshot=quality_review.required_actions if quality_review else [],
            markdown_patch=markdown_patch,
            change_summary=change_summary,
            review_metadata={
                "generator_version": HUMAN_REVIEW_GENERATOR_VERSION,
                "generated_at": utc_now_iso(),
                "source_draft_version": source_draft.version,
                "quality_review_id": str(quality_review.review_id) if quality_review else None,
                "quality_review_status": quality_review.status.value if quality_review else None,
                "quality_review_score": quality_review.score if quality_review else None,
                "revision_notes": revision_notes,
            },
            created_by=created_by,
        )
        self.session.add(revision)
        self.session.flush()

        result_draft = ReportDraft(
            workspace=task.workspace,
            task=task,
            version=version,
            title=source_draft.title,
            status=ReportDraftStatus.READY if coverage["sections_needing_evidence_count"] == 0 else ReportDraftStatus.NEEDS_EVIDENCE,
            markdown=markdown,
            sections=revised_sections,
            evidence_ids=evidence_ids,
            chart_suggestions=chart_suggestions,
            coverage=coverage,
            draft_metadata=build_result_draft_metadata(
                source_draft=source_draft,
                revision=revision,
                quality_review=quality_review,
                reviewer_id=reviewer_id,
                instruction=instruction,
                data_cutoff=data_cutoff,
                created_by=created_by,
            ),
            created_by=created_by,
        )
        self.session.add(result_draft)
        self.session.flush()

        markdown_path = self._write_markdown_file(task.task_id, result_draft.version, result_draft.markdown)
        result_draft.draft_metadata = {**result_draft.draft_metadata, "markdown_path": str(markdown_path)}
        report_artifact = self._write_report_artifact(task, result_draft, markdown_path)
        chart_artifacts = self._write_chart_artifacts(task, result_draft)
        self._update_chart_artifact_ids(result_draft, chart_artifacts)

        revision.result_draft = result_draft
        revision.review_metadata = {
            **revision.review_metadata,
            "result_draft_id": str(result_draft.draft_id),
            "result_draft_version": result_draft.version,
            "report_artifact_id": str(report_artifact.artifact_id),
            "chart_artifact_ids": [str(artifact.artifact_id) for artifact in chart_artifacts],
        }
        revision_artifact = self._write_revision_artifact(task, revision, result_draft, report_artifact, chart_artifacts)
        self._write_operation_log(task, revision, result_draft, report_artifact, revision_artifact, created_by)
        self._mark_revision_pools(task)
        self.session.commit()

        return HumanReviewRevisionSummary(
            task_id=task_id,
            source_draft_id=source_draft.draft_id,
            result_draft_id=result_draft.draft_id,
            created=True,
            revision=revision,
            draft=result_draft,
        )

    def _get_task(self, task_id: UUID) -> ResearchTask:
        task = self.session.get(ResearchTask, task_id)
        if task is None:
            raise HumanReviewError("未找到研究任务。", status_code=404)
        return task

    def _get_ready_task(self, task_id: UUID) -> ResearchTask:
        task = self._get_task(task_id)
        if task.workspace is None:
            raise HumanReviewError("共享工作区尚未初始化，请先确认研究计划。", status_code=409)
        if task.workspace.init_status != WorkspaceInitStatus.READY:
            raise HumanReviewError("共享工作区尚未就绪，请稍后重试或检查任务详情。", status_code=409)
        return task

    def _get_draft(self, task_id: UUID, draft_id: UUID) -> ReportDraft:
        draft = self.session.get(ReportDraft, draft_id)
        if draft is None or draft.task_id != task_id:
            raise HumanReviewError("报告初稿不存在。", status_code=404)
        return draft

    def _resolve_quality_review(self, task_id: UUID, draft_id: UUID, review_id: UUID | None) -> ReviewRecord | None:
        if review_id is not None:
            review = self.session.get(ReviewRecord, review_id)
            if review is None or review.task_id != task_id or review.draft_id != draft_id:
                raise HumanReviewError("质量门禁记录不存在或不属于当前报告初稿。", status_code=404)
            return review
        return self.session.scalars(
            select(ReviewRecord).where(ReviewRecord.task_id == task_id, ReviewRecord.draft_id == draft_id).order_by(desc(ReviewRecord.created_at))
        ).first()

    def _resolve_section(self, draft: ReportDraft, section_id: str | None, quality_review: ReviewRecord | None) -> dict:
        if not draft.sections:
            raise HumanReviewError("报告初稿没有可修订章节。", status_code=409)

        selected_id = section_id or infer_section_id_for_revision(draft, quality_review)
        for section in draft.sections:
            if section.get("section_id") == selected_id:
                return section
        raise HumanReviewError("报告章节不存在。", status_code=404)

    def _next_draft_version(self, task_id: UUID) -> int:
        latest_version = self.session.scalar(select(func.max(ReportDraft.version)).where(ReportDraft.task_id == task_id))
        return int(latest_version or 0) + 1

    def _load_evidence_in_order(self, task_id: UUID, evidence_ids: list[str], previous_order: list[str]) -> list[Evidence]:
        ordered_ids = order_evidence_ids(evidence_ids, previous_order)
        if not ordered_ids:
            return []
        uuid_ids = [UUID(evidence_id) for evidence_id in ordered_ids]
        statement = select(Evidence).where(Evidence.task_id == task_id, Evidence.evidence_id.in_(uuid_ids))
        evidence_by_id = {str(item.evidence_id): item for item in self.session.scalars(statement).all()}
        return [evidence_by_id[evidence_id] for evidence_id in ordered_ids if evidence_id in evidence_by_id]

    def _write_markdown_file(self, task_id: UUID, version: int, markdown: str):
        report_dir = resolve_storage_root() / "reports" / str(task_id)
        report_dir.mkdir(parents=True, exist_ok=True)
        path = report_dir / f"draft-v{version}.md"
        path.write_text(markdown, encoding="utf-8")
        return path

    def _write_report_artifact(self, task: ResearchTask, draft: ReportDraft, markdown_path) -> WorkspaceArtifact:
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
                "generator_version": HUMAN_REVIEW_GENERATOR_VERSION,
            },
        )
        self.session.add(artifact)
        self.session.flush()
        return artifact

    def _write_chart_artifacts(self, task: ResearchTask, draft: ReportDraft) -> list[WorkspaceArtifact]:
        artifacts: list[WorkspaceArtifact] = []
        for suggestion in draft.chart_suggestions:
            asset_metadata = write_chart_asset_files(task.task_id, draft, suggestion)
            artifact = WorkspaceArtifact(
                workspace=task.workspace,
                task=task,
                artifact_type="chart_draft",
                owner_agent_id="CodeWizard",
                status=WorkspaceArtifactStatus.READY,
                artifact_metadata=chart_artifact_metadata(draft, suggestion, asset_metadata, HUMAN_REVIEW_GENERATOR_VERSION),
            )
            self.session.add(artifact)
            artifacts.append(artifact)
        self.session.flush()
        return artifacts

    def _update_chart_artifact_ids(self, draft: ReportDraft, chart_artifacts: list[WorkspaceArtifact]) -> None:
        artifact_by_chart_id = {artifact.artifact_metadata.get("chart_id"): artifact for artifact in chart_artifacts}
        draft.chart_suggestions = [
            {
                **suggestion,
                "status": "ready",
                "artifact_id": str(artifact_by_chart_id[suggestion["chart_id"]].artifact_id) if suggestion.get("chart_id") in artifact_by_chart_id else None,
                "asset_path": artifact_by_chart_id[suggestion["chart_id"]].artifact_metadata.get("asset_path") if suggestion.get("chart_id") in artifact_by_chart_id else None,
                "data_path": artifact_by_chart_id[suggestion["chart_id"]].artifact_metadata.get("data_path") if suggestion.get("chart_id") in artifact_by_chart_id else None,
                "asset_checksum": artifact_by_chart_id[suggestion["chart_id"]].artifact_metadata.get("asset_checksum") if suggestion.get("chart_id") in artifact_by_chart_id else None,
                "data_checksum": artifact_by_chart_id[suggestion["chart_id"]].artifact_metadata.get("data_checksum") if suggestion.get("chart_id") in artifact_by_chart_id else None,
                "preview_url": chart_asset_url(draft.task_id, draft.draft_id, suggestion["chart_id"], "svg"),
                "data_url": chart_asset_url(draft.task_id, draft.draft_id, suggestion["chart_id"], "data"),
                "generated_at": artifact_by_chart_id[suggestion["chart_id"]].artifact_metadata.get("generated_at") if suggestion.get("chart_id") in artifact_by_chart_id else None,
            }
            for suggestion in draft.chart_suggestions
        ]

    def _write_revision_artifact(
        self,
        task: ResearchTask,
        revision: HumanReview,
        result_draft: ReportDraft,
        report_artifact: WorkspaceArtifact,
        chart_artifacts: list[WorkspaceArtifact],
    ) -> WorkspaceArtifact:
        artifact = WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type="human_review_revision",
            owner_agent_id="LeadWriter",
            status=WorkspaceArtifactStatus.READY,
            artifact_metadata={
                "revision_id": str(revision.revision_id),
                "source_draft_id": str(revision.source_draft_id),
                "result_draft_id": str(result_draft.draft_id),
                "result_draft_version": result_draft.version,
                "quality_review_id": str(revision.quality_review_id) if revision.quality_review_id else None,
                "revision_mode": revision.revision_mode.value,
                "section_id": revision.section_id,
                "change_summary": revision.change_summary,
                "report_artifact_id": str(report_artifact.artifact_id),
                "chart_artifact_ids": [str(artifact.artifact_id) for artifact in chart_artifacts],
                "generator_version": HUMAN_REVIEW_GENERATOR_VERSION,
            },
        )
        self.session.add(artifact)
        self.session.flush()
        return artifact

    def _write_operation_log(
        self,
        task: ResearchTask,
        revision: HumanReview,
        result_draft: ReportDraft,
        report_artifact: WorkspaceArtifact,
        revision_artifact: WorkspaceArtifact,
        actor_id: str,
    ) -> None:
        self.session.add(
            OperationLog(
                task=task,
                actor_id=actor_id,
                action="human_review_revision_applied",
                target_type="report_draft",
                target_id=str(result_draft.draft_id),
                details={
                    "revision_id": str(revision.revision_id),
                    "source_draft_id": str(revision.source_draft_id),
                    "result_draft_id": str(result_draft.draft_id),
                    "result_draft_version": result_draft.version,
                    "quality_review_id": str(revision.quality_review_id) if revision.quality_review_id else None,
                    "revision_mode": revision.revision_mode.value,
                    "section_id": revision.section_id,
                    "report_artifact_id": str(report_artifact.artifact_id),
                    "revision_artifact_id": str(revision_artifact.artifact_id),
                    "generator_version": HUMAN_REVIEW_GENERATOR_VERSION,
                },
            )
        )

    def _mark_revision_pools(self, task: ResearchTask) -> None:
        if task.workspace is None:
            return
        task.workspace.draft_pool_status = WorkspacePoolStatus.ACTIVE
        task.workspace.review_record_status = WorkspacePoolStatus.ACTIVE
        task.workspace.pool_statuses = {
            **(task.workspace.pool_statuses or {}),
            "draft": WorkspacePoolStatus.ACTIVE.value,
            "review": WorkspacePoolStatus.ACTIVE.value,
        }


def infer_section_id_for_revision(draft: ReportDraft, quality_review: ReviewRecord | None) -> str:
    if quality_review is not None:
        for section_review in quality_review.section_reviews:
            if section_review.get("missing_evidence_count", 0) or section_review.get("source_unavailable_count", 0):
                return str(section_review["section_id"])
        for finding in quality_review.findings:
            if finding.get("section_id"):
                return str(finding["section_id"])
    for section in draft.sections:
        if section.get("status") == "needs_evidence" or section.get("missing_evidence_note"):
            return str(section["section_id"])
    return str(draft.sections[0]["section_id"])


def relevant_findings(review: ReviewRecord, section_id: str) -> list[dict]:
    return [finding for finding in review.findings if str(finding.get("section_id")) == section_id]


def build_revised_section(
    *,
    section: dict,
    findings: list[dict],
    revision_mode: HumanReviewRevisionMode,
    instruction: str,
    replacement_summary: str | None,
    replacement_claims: list[dict] | None,
    clear_missing_evidence_note: bool,
) -> tuple[dict, dict]:
    revised = deepcopy(section)
    blocker_claim_ids = {
        str(finding["claim_id"])
        for finding in findings
        if finding.get("claim_id") and finding.get("support_status") in BLOCKING_SUPPORT_STATUSES
    }
    weak_claim_ids = {
        str(finding["claim_id"])
        for finding in findings
        if finding.get("claim_id") and finding.get("support_status") == "weak_support"
    }
    if replacement_claims is not None:
        claims = [normalize_claim(claim, section_id=str(section["section_id"]), index=index) for index, claim in enumerate(replacement_claims, start=1)]
        dropped_claim_ids = []
        downgraded_claim_ids = [claim["claim_id"] for claim in claims if claim["status"] == "needs_review"]
    else:
        claims, dropped_claim_ids, downgraded_claim_ids = revise_claims(
            section_id=str(section["section_id"]),
            claims=section.get("claims", []),
            blocker_claim_ids=blocker_claim_ids,
            weak_claim_ids=weak_claim_ids,
            revision_mode=revision_mode,
        )

    evidence_ids = collect_claim_evidence_ids(claims)
    revised["claims"] = claims
    revised["evidence_ids"] = evidence_ids
    revised["summary"] = replacement_summary or build_revision_summary(
        original_summary=str(section.get("summary", "")),
        instruction=instruction,
        findings=findings,
        dropped_count=len(dropped_claim_ids),
        downgraded_count=len(downgraded_claim_ids),
        revision_mode=revision_mode,
    )
    if evidence_ids:
        revised["status"] = "ready"
        revised["missing_evidence_note"] = None if clear_missing_evidence_note else section.get("missing_evidence_note")
    else:
        revised["status"] = "needs_evidence"
        revised["missing_evidence_note"] = "已删除无证据或不可复查断言，仍需补充可复查证据后再输出确定性结论。"

    revision_notes = {
        "findings_used_count": len(findings),
        "dropped_claim_ids": dropped_claim_ids,
        "downgraded_claim_ids": downgraded_claim_ids,
        "replacement_claim_count": len(replacement_claims) if replacement_claims is not None else None,
        "evidence_ids_preserved": evidence_ids,
        "clear_missing_evidence_note": clear_missing_evidence_note,
    }
    return revised, revision_notes


def revise_claims(
    *,
    section_id: str,
    claims: list[dict],
    blocker_claim_ids: set[str],
    weak_claim_ids: set[str],
    revision_mode: HumanReviewRevisionMode,
) -> tuple[list[dict], list[str], list[str]]:
    revised_claims: list[dict] = []
    dropped_claim_ids: list[str] = []
    downgraded_claim_ids: list[str] = []
    for index, claim in enumerate(claims, start=1):
        normalized = normalize_claim(claim, section_id=section_id, index=index)
        claim_id = normalized["claim_id"]
        if claim_id in blocker_claim_ids or not normalized["evidence_ids"]:
            dropped_claim_ids.append(claim_id)
            continue
        if claim_id in weak_claim_ids or revision_mode in {HumanReviewRevisionMode.MANUAL_EDIT, HumanReviewRevisionMode.MIXED}:
            normalized = downgrade_claim_for_review(normalized)
            downgraded_claim_ids.append(claim_id)
        revised_claims.append(normalized)
    return revised_claims, dropped_claim_ids, downgraded_claim_ids


def normalize_claim(claim: dict, *, section_id: str, index: int) -> dict:
    claim_id = str(claim.get("claim_id") or f"{section_id}-R{index}")
    confidence = claim.get("confidence", 60)
    try:
        confidence_value = int(confidence)
    except (TypeError, ValueError):
        confidence_value = 60
    return {
        "claim_id": claim_id,
        "claim_type": str(claim.get("claim_type") or "inference"),
        "claim_text": str(claim.get("claim_text") or "人审修订后待补充确定性表述。"),
        "confidence": max(min(confidence_value, 95), 0),
        "status": str(claim.get("status") or "supported"),
        "evidence_ids": [str(evidence_id) for evidence_id in claim.get("evidence_ids", [])],
    }


def downgrade_claim_for_review(claim: dict) -> dict:
    claim_text = claim["claim_text"]
    if "需人工复核" not in claim_text:
        claim_text = f"{claim_text}（需人工复核）"
    return {
        **claim,
        "claim_text": claim_text,
        "confidence": min(int(claim.get("confidence", 60)), 60),
        "status": "needs_review",
    }


def build_revision_summary(
    *,
    original_summary: str,
    instruction: str,
    findings: list[dict],
    dropped_count: int,
    downgraded_count: int,
    revision_mode: HumanReviewRevisionMode,
) -> str:
    mode_label = {
        HumanReviewRevisionMode.SECTION_RERUN: "章节重跑",
        HumanReviewRevisionMode.MANUAL_EDIT: "人工改写",
        HumanReviewRevisionMode.MIXED: "混合修订",
    }[revision_mode]
    action_parts = [f"采用{mode_label}处理 {len(findings)} 条门禁问题"]
    if dropped_count:
        action_parts.append(f"删除 {dropped_count} 条无证据或不可复查断言")
    if downgraded_count:
        action_parts.append(f"降级 {downgraded_count} 条弱证据断言")
    if len(action_parts) == 1:
        action_parts.append("保留可复查证据绑定")
    base_summary = trim_sentence(original_summary or "本章节已进入人审修订。", 180)
    reviewer_instruction = trim_sentence(instruction, 220)
    return f"{base_summary} 人审修订：{'；'.join(action_parts)}。复核意见：{reviewer_instruction}"


def replace_section(sections: list[dict], section_id: str, replacement: dict) -> list[dict]:
    return [deepcopy(replacement) if str(section.get("section_id")) == section_id else deepcopy(section) for section in sections]


def collect_section_evidence_ids(sections: list[dict]) -> list[str]:
    evidence_ids: list[str] = []
    for section in sections:
        evidence_ids.extend(str(evidence_id) for evidence_id in section.get("evidence_ids", []))
        evidence_ids.extend(collect_claim_evidence_ids(section.get("claims", [])))
    return dedupe_preserving_order(evidence_ids)


def collect_claim_evidence_ids(claims: list[dict]) -> list[str]:
    return dedupe_preserving_order(str(evidence_id) for claim in claims for evidence_id in claim.get("evidence_ids", []))


def dedupe_preserving_order(values) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def order_evidence_ids(evidence_ids: list[str], previous_order: list[str]) -> list[str]:
    previous = [str(evidence_id) for evidence_id in previous_order]
    remaining = [evidence_id for evidence_id in evidence_ids if evidence_id not in previous]
    return [evidence_id for evidence_id in previous if evidence_id in evidence_ids] + remaining


def rebuild_coverage(previous_coverage: dict, sections: list[dict], evidence_ids: list[str]) -> dict:
    section_count = len(sections)
    sections_ready_count = sum(1 for section in sections if section.get("status") == "ready")
    sections_needing_evidence_count = section_count - sections_ready_count
    claim_count = sum(len(section.get("claims", [])) for section in sections)
    supported_claim_count = sum(1 for section in sections for claim in section.get("claims", []) if claim.get("evidence_ids"))
    coverage_percent = round((supported_claim_count / claim_count) * 100) if claim_count else 0
    return {
        **(previous_coverage or {}),
        "section_count": section_count,
        "sections_ready_count": sections_ready_count,
        "sections_needing_evidence_count": sections_needing_evidence_count,
        "used_evidence_count": len(evidence_ids),
        "claim_count": claim_count,
        "supported_claim_count": supported_claim_count,
        "coverage_percent": coverage_percent,
        "missing_sections": [str(section.get("title", "")) for section in sections if section.get("status") != "ready"],
    }


def clone_chart_suggestions(chart_suggestions: list[dict]) -> list[dict]:
    return [strip_chart_asset_fields(deepcopy(suggestion)) for suggestion in chart_suggestions]


def build_markdown_patch(previous_markdown: str, next_markdown: str) -> str:
    diff = difflib.unified_diff(
        previous_markdown.splitlines(),
        next_markdown.splitlines(),
        fromfile="source-draft.md",
        tofile="human-review-draft.md",
        lineterm="",
    )
    return "\n".join(diff)


def build_change_summary(*, section_title: str, revision_notes: dict, quality_review: ReviewRecord | None, instruction: str) -> str:
    review_part = "未绑定质量门禁记录"
    if quality_review is not None:
        review_part = f"基于质量门禁 {quality_review.status.value}（评分 {quality_review.score}）"
    dropped_count = len(revision_notes.get("dropped_claim_ids") or [])
    downgraded_count = len(revision_notes.get("downgraded_claim_ids") or [])
    return (
        f"{review_part}修订“{section_title}”：删除 {dropped_count} 条阻断断言，"
        f"降级 {downgraded_count} 条需复核断言，并保留 {len(revision_notes.get('evidence_ids_preserved') or [])} 条证据绑定。"
        f"人审意见：{trim_sentence(instruction, 180)}"
    )


def build_result_draft_metadata(
    *,
    source_draft: ReportDraft,
    revision: HumanReview,
    quality_review: ReviewRecord | None,
    reviewer_id: str,
    instruction: str,
    data_cutoff: str,
    created_by: str,
) -> dict:
    metadata = {key: value for key, value in (source_draft.draft_metadata or {}).items() if key != "markdown_path"}
    metadata.update(
        {
            "generator_version": HUMAN_REVIEW_GENERATOR_VERSION,
            "source_draft_id": str(source_draft.draft_id),
            "source_draft_version": source_draft.version,
            "human_revision_id": str(revision.revision_id),
            "quality_review_id": str(quality_review.review_id) if quality_review else None,
            "revision_mode": revision.revision_mode.value,
            "section_id": revision.section_id,
            "reviewer_id": reviewer_id,
            "instruction": instruction,
            "data_cutoff": data_cutoff,
            "generated_at": utc_now_iso(),
            "created_by": created_by,
        }
    )
    return metadata


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
