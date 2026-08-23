from __future__ import annotations

import hashlib
import json
import math
import re
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID
from xml.sax.saxutils import escape as xml_escape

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
from app.services.chart_recipe_catalog import CHART_RECIPES, ChartRecipe
from app.services.report_template_catalog import ReportTemplateDefinition, get_report_template
from app.services.source_ingestion_service import resolve_storage_root

GENERATOR_VERSION = "rule_based_report_v1"
CHART_ASSET_GENERATOR_VERSION = "rule_based_chart_asset_v1"
CHART_INTERPRETATION_GENERATOR_VERSION = "rule_based_chart_interpretation_v1"
CHART_EDIT_GENERATOR_VERSION = "manual_chart_edit_v1"
CHART_WIDTH = 960
CHART_HEIGHT = 540
CHART_GENERATED_FIELDS = {
    "artifact_id",
    "asset_path",
    "data_path",
    "asset_checksum",
    "data_checksum",
    "preview_url",
    "data_url",
    "generated_at",
}
CHART_EDITABLE_FIELDS = ("title", "chart_type", "description", "unit", "region", "time_range")
CHART_REQUIRED_EDITABLE_FIELDS = {"title", "chart_type", "description"}
CHART_DATA_POINT_EDITABLE_FIELDS = ("label", "value_text", "numeric_value", "unit", "region", "time_range", "source_name", "source_location")
CHART_INTERPRETATION_EDITABLE_FIELDS = ("summary", "key_observations", "review_notes")
CHART_EDIT_HISTORY_LIMIT = 10


@dataclass(frozen=True)
class ReportDraftGenerationSummary:
    task_id: UUID
    created: bool
    evidence_count: int
    sections_ready_count: int
    sections_needing_evidence_count: int
    chart_count: int
    draft: ReportDraft


@dataclass(frozen=True)
class DraftChartUpdateSummary:
    task_id: UUID
    draft_id: UUID
    chart_id: str
    updated: bool
    chart: dict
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

    def get_chart_asset_path(self, task_id: UUID, draft_id: UUID, chart_id: str, *, asset_kind: str) -> Path:
        draft = self.get_draft(task_id, draft_id)
        suggestion = find_chart_suggestion(draft, chart_id)
        path_key = "asset_path" if asset_kind == "svg" else "data_path"
        path_value = suggestion.get(path_key)
        if not path_value:
            raise ReportDraftError("图表资产尚未生成，请重新生成报告初稿。", status_code=404)
        path = Path(str(path_value))
        storage_root = resolve_storage_root().resolve()
        resolved_path = path.resolve()
        if not resolved_path.is_relative_to(storage_root) or not resolved_path.exists():
            raise ReportDraftError("图表资产文件不存在，请重新生成报告初稿。", status_code=404)
        return resolved_path

    def update_chart(self, task_id: UUID, draft_id: UUID, chart_id: str, *, update: dict) -> DraftChartUpdateSummary:
        task = self._get_ready_task(task_id)
        draft = self.get_draft(task_id, draft_id)
        original_suggestion = deepcopy(find_chart_suggestion(draft, chart_id))
        edited_by = str(update.get("edited_by") or "local-user").strip() or "local-user"
        edit_note = clean_optional_string(update.get("edit_note"))
        edited_at = utc_now_iso()

        updated_suggestion, changed_fields = apply_chart_update(
            original_suggestion,
            update,
            edited_at=edited_at,
            edited_by=edited_by,
            edit_note=edit_note,
        )
        if not changed_fields:
            return DraftChartUpdateSummary(
                task_id=task_id,
                draft_id=draft_id,
                chart_id=chart_id,
                updated=False,
                chart=original_suggestion,
                draft=draft,
            )

        artifact = self._upsert_chart_artifact(task, draft, original_suggestion, updated_suggestion)
        updated_suggestion = chart_suggestion_with_artifact(draft, updated_suggestion, artifact)
        draft.chart_suggestions = replace_chart_suggestion(draft.chart_suggestions, chart_id, updated_suggestion)

        evidence = self._load_evidence_in_order(task_id, draft.evidence_ids)
        evidence_aliases = {item.evidence_id: f"E{index}" for index, item in enumerate(evidence, start=1)}
        if draft.draft_metadata.get("report_template"):
            task.report_template = get_report_template(draft.draft_metadata.get("report_template")).key
        data_cutoff = str(draft.draft_metadata.get("data_cutoff") or infer_data_cutoff(evidence))
        draft.markdown = render_markdown(
            task,
            draft.title,
            draft.version,
            data_cutoff,
            draft.sections,
            evidence,
            evidence_aliases,
            draft.chart_suggestions,
            draft.coverage,
        )
        markdown_path = self._write_markdown_file(task.task_id, draft.version, draft.markdown)
        draft.draft_metadata = chart_edit_draft_metadata(
            draft.draft_metadata,
            chart_id=chart_id,
            changed_fields=changed_fields,
            edited_by=edited_by,
            edited_at=edited_at,
            edit_note=edit_note,
            markdown_path=markdown_path,
        )
        self._update_report_artifact_metadata(draft, markdown_path)
        self._write_chart_update_operation_log(
            task=task,
            draft=draft,
            original_suggestion=original_suggestion,
            updated_suggestion=updated_suggestion,
            changed_fields=changed_fields,
            edited_by=edited_by,
            edit_note=edit_note,
            artifact=artifact,
        )
        AgentRunService(self.session).record(
            task=task,
            agent_id="CodeWizard",
            input_summary={
                "action": "chart_asset_regeneration",
                "draft_id": str(draft.draft_id),
                "draft_version": draft.version,
                "chart_id": chart_id,
                "changed_fields": changed_fields,
            },
            output_summary={
                "action": "chart_asset_regeneration",
                "chart_id": chart_id,
                "chart_artifact_id": str(artifact.artifact_id),
                "asset_checksum": updated_suggestion.get("asset_checksum"),
                "data_checksum": updated_suggestion.get("data_checksum"),
                "generator_version": CHART_EDIT_GENERATOR_VERSION,
            },
            status="succeeded",
            handoff_to="CriticMaster",
        )
        self._mark_chart_pool(task, WorkspacePoolStatus.ACTIVE)
        self.session.commit()
        return DraftChartUpdateSummary(
            task_id=task_id,
            draft_id=draft_id,
            chart_id=chart_id,
            updated=True,
            chart=updated_suggestion,
            draft=draft,
        )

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
        report_template = get_report_template(task.report_template)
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
        if (
            latest is not None
            and not force
            and latest.draft_metadata.get("evidence_fingerprint") == evidence_fingerprint
            and latest.draft_metadata.get("report_template") == report_template.key.value
        ):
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
                "report_template": draft_payload["template"]["key"],
                "template_name": draft_payload["template"]["name"],
                "template_version": draft_payload["template"]["version"],
                "template_description": draft_payload["template"]["description"],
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

    def _load_evidence_in_order(self, task_id: UUID, evidence_ids: list) -> list[Evidence]:
        ordered_ids = [str(evidence_id) for evidence_id in evidence_ids if evidence_id]
        if not ordered_ids:
            return []
        uuid_ids = [UUID(evidence_id) for evidence_id in ordered_ids]
        statement = select(Evidence).where(Evidence.task_id == task_id, Evidence.evidence_id.in_(uuid_ids))
        evidence_by_id = {str(item.evidence_id): item for item in self.session.scalars(statement).all()}
        return [evidence_by_id[evidence_id] for evidence_id in ordered_ids if evidence_id in evidence_by_id]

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
                "report_template": draft.draft_metadata.get("report_template"),
                "template_name": draft.draft_metadata.get("template_name"),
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
            asset_metadata = write_chart_asset_files(task.task_id, draft, suggestion)
            artifact = WorkspaceArtifact(
                workspace=task.workspace,
                task=task,
                artifact_type="chart_draft",
                owner_agent_id="CodeWizard",
                status=WorkspaceArtifactStatus.READY,
                artifact_metadata=chart_artifact_metadata(draft, suggestion, asset_metadata, GENERATOR_VERSION),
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
            if artifact is None:
                suggestions.append({**suggestion, "artifact_id": None})
                continue
            suggestions.append(chart_suggestion_with_artifact(draft, suggestion, artifact))
        draft.chart_suggestions = suggestions

    def _upsert_chart_artifact(
        self,
        task: ResearchTask,
        draft: ReportDraft,
        original_suggestion: dict,
        updated_suggestion: dict,
    ) -> WorkspaceArtifact:
        asset_metadata = write_chart_asset_files(task.task_id, draft, updated_suggestion)
        artifact = self._find_chart_artifact(draft, original_suggestion)
        if artifact is None:
            artifact = WorkspaceArtifact(
                workspace=task.workspace,
                task=task,
                artifact_type="chart_draft",
                owner_agent_id="CodeWizard",
                status=WorkspaceArtifactStatus.READY,
                artifact_metadata={},
            )
            self.session.add(artifact)
        artifact.owner_agent_id = "CodeWizard"
        artifact.status = WorkspaceArtifactStatus.READY
        artifact.artifact_metadata = chart_artifact_metadata(draft, updated_suggestion, asset_metadata, CHART_EDIT_GENERATOR_VERSION)
        self.session.flush()
        return artifact

    def _find_chart_artifact(self, draft: ReportDraft, suggestion: dict) -> WorkspaceArtifact | None:
        artifact_id = suggestion.get("artifact_id")
        if artifact_id:
            try:
                artifact = self.session.get(WorkspaceArtifact, UUID(str(artifact_id)))
            except ValueError:
                artifact = None
            if artifact is not None and artifact.task_id == draft.task_id and artifact.artifact_type == "chart_draft":
                return artifact
        statement = select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == draft.task_id, WorkspaceArtifact.artifact_type == "chart_draft")
        for artifact in self.session.scalars(statement).all():
            metadata = artifact.artifact_metadata or {}
            if metadata.get("draft_id") == str(draft.draft_id) and metadata.get("chart_id") == suggestion.get("chart_id"):
                return artifact
        return None

    def _update_report_artifact_metadata(self, draft: ReportDraft, markdown_path: Path) -> None:
        statement = select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == draft.task_id, WorkspaceArtifact.artifact_type == "report_draft_markdown")
        for artifact in self.session.scalars(statement).all():
            metadata = artifact.artifact_metadata or {}
            if metadata.get("draft_id") != str(draft.draft_id):
                continue
            artifact.artifact_metadata = {
                **metadata,
                "path": str(markdown_path),
                "title": draft.title,
                "status": draft.status.value,
                "evidence_ids": draft.evidence_ids,
                "coverage": draft.coverage,
                "chart_edit_count": draft.draft_metadata.get("chart_edit_count", 0),
                "last_chart_edited_at": draft.draft_metadata.get("last_chart_edited_at"),
                "last_chart_edited_by": draft.draft_metadata.get("last_chart_edited_by"),
            }
            break

    def _write_chart_update_operation_log(
        self,
        *,
        task: ResearchTask,
        draft: ReportDraft,
        original_suggestion: dict,
        updated_suggestion: dict,
        changed_fields: list[str],
        edited_by: str,
        edit_note: str | None,
        artifact: WorkspaceArtifact,
    ) -> None:
        self.session.add(
            OperationLog(
                task=task,
                actor_id=edited_by,
                action="chart_suggestion_updated",
                target_type="report_draft_chart",
                target_id=f"{draft.draft_id}:{updated_suggestion.get('chart_id')}",
                details={
                    "draft_id": str(draft.draft_id),
                    "draft_version": draft.version,
                    "chart_id": updated_suggestion.get("chart_id"),
                    "changed_fields": changed_fields,
                    "edit_revision": updated_suggestion.get("edit_revision"),
                    "edit_note": edit_note,
                    "previous": chart_update_snapshot(original_suggestion),
                    "current": chart_update_snapshot(updated_suggestion),
                    "chart_artifact_id": str(artifact.artifact_id),
                    "generator_version": CHART_EDIT_GENERATOR_VERSION,
                },
            )
        )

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
                    "report_template": draft.draft_metadata.get("report_template"),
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


def apply_chart_update(suggestion: dict, update: dict, *, edited_at: str, edited_by: str, edit_note: str | None) -> tuple[dict, list[str]]:
    updated = deepcopy(suggestion)
    changed_fields: list[str] = []

    for field in CHART_EDITABLE_FIELDS:
        if field not in update:
            continue
        value = normalize_chart_field(field, update.get(field))
        if updated.get(field) != value:
            updated[field] = value
            changed_fields.append(field)

    if "data_points" in update:
        data_points = normalize_chart_data_points(updated.get("data_points") or [], update.get("data_points") or [])
        if data_points != (updated.get("data_points") or []):
            updated["data_points"] = data_points
            updated["evidence_ids"] = [point["evidence_id"] for point in data_points if point.get("evidence_id")]
            changed_fields.append("data_points")
            changed_fields.append("evidence_ids")

    interpretation_patch = update.get("interpretation") if isinstance(update.get("interpretation"), dict) else None
    interpretation, interpretation_changed = apply_chart_interpretation_update(
        suggestion.get("interpretation") or {},
        updated,
        interpretation_patch,
        auto_refresh=bool({"title", "chart_type", "description", "data_points"} & set(changed_fields)),
        edited_at=edited_at,
        edited_by=edited_by,
    )
    if interpretation_changed:
        updated["interpretation"] = interpretation
        changed_fields.append("interpretation")

    changed_fields = dedupe_preserving_order(changed_fields)
    if changed_fields:
        edit_record = {
            "edited_at": edited_at,
            "edited_by": edited_by,
            "edit_note": edit_note,
            "changed_fields": changed_fields,
            "generator_version": CHART_EDIT_GENERATOR_VERSION,
        }
        history = list(updated.get("edit_history") or [])
        updated["edit_history"] = [*history, edit_record][-CHART_EDIT_HISTORY_LIMIT:]
        updated["edit_revision"] = int(updated.get("edit_revision") or 0) + 1
        updated["last_edited_at"] = edited_at
        updated["last_edited_by"] = edited_by
    return updated, changed_fields


def normalize_chart_field(field: str, value) -> str | None:
    if field in CHART_REQUIRED_EDITABLE_FIELDS:
        cleaned = str(value or "").strip()
        if not cleaned:
            raise ReportDraftError("图表标题、类型和说明不能为空。", status_code=422)
        if field == "chart_type" and cleaned not in {"table", "line", "bar", "network"}:
            raise ReportDraftError("图表类型不在允许范围内。", status_code=422)
        return cleaned
    return clean_optional_string(value)


def normalize_chart_data_points(existing_points: list[dict], point_updates: list[dict]) -> list[dict]:
    existing_by_evidence_id = {str(point.get("evidence_id")): point for point in existing_points if point.get("evidence_id")}
    normalized: list[dict] = []
    for index, point_update in enumerate(point_updates):
        patch = point_update if isinstance(point_update, dict) else {}
        if patch.get("included") is False:
            continue
        evidence_id = str(patch.get("evidence_id")) if patch.get("evidence_id") else None
        base = deepcopy(existing_by_evidence_id.get(evidence_id or "") or (existing_points[index] if index < len(existing_points) else {}))
        if evidence_id:
            base["evidence_id"] = evidence_id
        if not base.get("evidence_id"):
            raise ReportDraftError("图表数据点必须保留证据 ID。", status_code=422)
        for field in CHART_DATA_POINT_EDITABLE_FIELDS:
            if field not in patch:
                continue
            if field == "numeric_value":
                base[field] = normalize_optional_float(patch.get(field))
            elif field == "label":
                label = str(patch.get(field) or "").strip()
                if not label:
                    raise ReportDraftError("图表数据点标签不能为空。", status_code=422)
                base[field] = label
            else:
                base[field] = clean_optional_string(patch.get(field))
        base["label"] = str(base.get("label") or base.get("subject") or "数据点").strip()
        normalized.append(base)
    if not normalized:
        raise ReportDraftError("图表至少需要保留一个数据点。", status_code=422)
    return normalized


def normalize_optional_float(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as error:
        raise ReportDraftError("图表数值必须是有效数字。", status_code=422) from error


def apply_chart_interpretation_update(
    current_interpretation: dict,
    suggestion: dict,
    patch: dict | None,
    *,
    auto_refresh: bool,
    edited_at: str,
    edited_by: str,
) -> tuple[dict, bool]:
    updated = deepcopy(current_interpretation)
    profile = chart_data_profile([], suggestion.get("data_points") or [])
    if auto_refresh and patch is None:
        updated["summary"] = chart_interpretation_summary(title=suggestion["title"], chart_type=suggestion["chart_type"], profile=profile)
        updated["key_observations"] = chart_key_observations(title=suggestion["title"], chart_type=suggestion["chart_type"], profile=profile)
        updated["review_notes"] = chart_review_notes(chart_type=suggestion["chart_type"], profile=profile)
        updated["generator_version"] = CHART_INTERPRETATION_GENERATOR_VERSION

    if patch is not None:
        for field in CHART_INTERPRETATION_EDITABLE_FIELDS:
            if field not in patch:
                continue
            if field == "summary":
                summary = str(patch.get(field) or "").strip()
                if not summary:
                    raise ReportDraftError("图表解读摘要不能为空。", status_code=422)
                updated[field] = summary
            else:
                updated[field] = normalize_string_list(patch.get(field))
        updated["generator_version"] = CHART_EDIT_GENERATOR_VERSION
        updated["last_edited_at"] = edited_at
        updated["last_edited_by"] = edited_by

    updated["data_profile"] = profile
    updated["source_description"] = suggestion.get("description")
    if suggestion.get("report_template"):
        updated.setdefault("template_key", suggestion.get("report_template"))
    return updated, updated != (current_interpretation or {})


def normalize_string_list(value) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ReportDraftError("图表解读列表格式不正确。", status_code=422)
    result = [str(item).strip() for item in value if str(item).strip()]
    return result[:6]


def clean_optional_string(value) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def replace_chart_suggestion(chart_suggestions: list[dict], chart_id: str, replacement: dict) -> list[dict]:
    return [deepcopy(replacement) if suggestion.get("chart_id") == chart_id else deepcopy(suggestion) for suggestion in chart_suggestions]


def chart_edit_draft_metadata(
    metadata: dict,
    *,
    chart_id: str,
    changed_fields: list[str],
    edited_by: str,
    edited_at: str,
    edit_note: str | None,
    markdown_path: Path,
) -> dict:
    edit_record = {
        "chart_id": chart_id,
        "edited_at": edited_at,
        "edited_by": edited_by,
        "edit_note": edit_note,
        "changed_fields": changed_fields,
        "generator_version": CHART_EDIT_GENERATOR_VERSION,
    }
    history = list((metadata or {}).get("chart_edit_history") or [])
    return {
        **(metadata or {}),
        "markdown_path": str(markdown_path),
        "chart_edit_count": int((metadata or {}).get("chart_edit_count") or 0) + 1,
        "last_chart_id": chart_id,
        "last_chart_edited_at": edited_at,
        "last_chart_edited_by": edited_by,
        "last_chart_changed_fields": changed_fields,
        "chart_edit_history": [*history, edit_record][-CHART_EDIT_HISTORY_LIMIT:],
    }


def chart_update_snapshot(suggestion: dict) -> dict:
    interpretation = suggestion.get("interpretation") if isinstance(suggestion.get("interpretation"), dict) else {}
    return {
        "chart_id": suggestion.get("chart_id"),
        "chart_type": suggestion.get("chart_type"),
        "title": suggestion.get("title"),
        "description": suggestion.get("description"),
        "evidence_count": len(suggestion.get("evidence_ids") or []),
        "data_point_count": len(suggestion.get("data_points") or []),
        "interpretation_summary": interpretation.get("summary"),
        "edit_revision": suggestion.get("edit_revision", 0),
    }


def dedupe_preserving_order(values) -> list:
    seen = set()
    result = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def build_report_draft(task: ResearchTask, evidence: list[Evidence], *, version: int, max_evidence_per_section: int) -> dict:
    report_template = get_report_template(task.report_template)
    evidence_aliases = {item.evidence_id: f"E{index}" for index, item in enumerate(evidence, start=1)}
    sections = build_sections(task, evidence, evidence_aliases, max_evidence_per_section, report_template)
    chart_suggestions = build_chart_suggestions(evidence, report_template)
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
        "report_template": report_template.key.value,
        "template_name": report_template.name,
        "template_version": report_template.version,
    }
    status = ReportDraftStatus.READY if sections_needing_evidence_count == 0 else ReportDraftStatus.NEEDS_EVIDENCE
    title = f"{task.industry_name}{report_template.title_suffix}"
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
        "template": report_template_payload(report_template),
    }


def report_template_payload(report_template: ReportTemplateDefinition) -> dict:
    return {
        "key": report_template.key.value,
        "name": report_template.name,
        "description": report_template.description,
        "version": report_template.version,
        "recommended_subjects": list(report_template.recommended_subjects),
        "section_ids": [section.section_id for section in report_template.sections],
        "chart_recipe_ids": list(report_template.chart_recipe_ids),
    }


def build_sections(
    task: ResearchTask,
    evidence: list[Evidence],
    evidence_aliases: dict[UUID, str],
    max_evidence_per_section: int,
    report_template: ReportTemplateDefinition | None = None,
) -> list[dict]:
    report_template = report_template or get_report_template(task.report_template)
    sections: list[dict] = []
    used_in_summary = sorted(evidence, key=lambda item: item.confidence_score, reverse=True)[:max_evidence_per_section]
    for template in report_template.sections:
        if template.section_id == "scope_method":
            section_evidence: list[Evidence] = []
        elif template.section_id == "executive_summary":
            section_evidence = used_in_summary
        else:
            subjects = set(template.subjects)
            section_evidence = [item for item in evidence if item.subject in subjects][:max_evidence_per_section]

        min_evidence = int(template.min_evidence)
        status = "ready" if len(section_evidence) >= min_evidence else "needs_evidence"
        claims = build_claims(template.section_id, section_evidence, evidence_aliases)
        missing_note = None if status == "ready" else f"当前证据池不足以支撑“{template.title}”，需要补充对应来源或人工判断。"
        sections.append(
            {
                "section_id": template.section_id,
                "title": template.title,
                "status": status,
                "summary": build_section_summary(task, template.section_id, section_evidence, status),
                "evidence_ids": [str(item.evidence_id) for item in section_evidence],
                "claims": claims,
                "missing_evidence_note": missing_note,
                "template_subjects": list(template.subjects),
                "min_evidence": template.min_evidence,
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


def build_chart_suggestions(evidence: list[Evidence], report_template: ReportTemplateDefinition | None = None) -> list[dict]:
    report_template = report_template or get_report_template(None)
    suggestions: list[dict] = []
    for recipe_id in report_template.chart_recipe_ids:
        recipe = CHART_RECIPES.get(recipe_id)
        if recipe is None:
            continue
        recipe_evidence = select_chart_evidence(evidence, recipe)
        if len(recipe_evidence) < recipe.min_points:
            continue
        if recipe.require_trend and not has_trend_signal(recipe_evidence):
            continue
        suggestions.append(
            chart_suggestion(
                recipe.chart_id,
                recipe.chart_type,
                recipe.title,
                recipe.description,
                recipe_evidence[: recipe.limit],
                report_template=report_template,
            )
        )
    return suggestions


def select_chart_evidence(evidence: list[Evidence], recipe: ChartRecipe) -> list[Evidence]:
    selected = evidence
    if recipe.subjects:
        subjects = set(recipe.subjects)
        selected = [item for item in selected if item.subject in subjects]
    if recipe.numeric_only:
        selected = [item for item in selected if item.numeric_value is not None]
    return selected


def has_trend_signal(evidence: list[Evidence]) -> bool:
    years = {year for item in evidence for year in re.findall(r"20\d{2}", item.time_range or item.evidence_text)}
    return len(years) >= 2 or len(evidence) >= 3


def chart_suggestion(
    chart_id: str,
    chart_type: str,
    title: str,
    description: str,
    evidence: list[Evidence],
    *,
    report_template: ReportTemplateDefinition | None = None,
) -> dict:
    data_points = [chart_data_point(item, index) for index, item in enumerate(evidence, start=1)]
    return {
        "chart_id": chart_id,
        "chart_type": chart_type,
        "title": title,
        "status": "draft",
        "description": description,
        "evidence_ids": [str(item.evidence_id) for item in evidence],
        "data_points": data_points,
        "interpretation": build_chart_interpretation(
            title=title,
            chart_type=chart_type,
            description=description,
            evidence=evidence,
            data_points=data_points,
            report_template=report_template,
        ),
        "unit": first_value(evidence, "unit"),
        "region": first_value(evidence, "region"),
        "time_range": first_value(evidence, "time_range"),
        "report_template": report_template.key.value if report_template else None,
    }


def chart_data_point(evidence: Evidence, index: int) -> dict:
    return {
        "evidence_id": str(evidence.evidence_id),
        "label": evidence.metric_name or evidence.subject or f"证据 {index}",
        "subject": evidence.subject,
        "metric_name": evidence.metric_name,
        "value_text": evidence.value_text,
        "numeric_value": float(evidence.numeric_value) if evidence.numeric_value is not None else None,
        "unit": evidence.unit,
        "region": evidence.region,
        "time_range": evidence.time_range,
        "source_name": evidence.source.source_name if evidence.source else None,
        "source_location": evidence.source_location,
        "confidence_score": evidence.confidence_score,
    }


def build_chart_interpretation(
    *,
    title: str,
    chart_type: str,
    description: str,
    evidence: list[Evidence],
    data_points: list[dict],
    report_template: ReportTemplateDefinition | None,
) -> dict:
    profile = chart_data_profile(evidence, data_points)
    summary = chart_interpretation_summary(title=title, chart_type=chart_type, profile=profile)
    return {
        "summary": summary,
        "key_observations": chart_key_observations(title=title, chart_type=chart_type, profile=profile),
        "review_notes": chart_review_notes(chart_type=chart_type, profile=profile),
        "data_profile": profile,
        "template_key": report_template.key.value if report_template else None,
        "template_name": report_template.name if report_template else None,
        "source_description": description,
        "generator_version": CHART_INTERPRETATION_GENERATOR_VERSION,
    }


def chart_data_profile(evidence: list[Evidence], data_points: list[dict]) -> dict:
    subjects = sorted({item.subject for item in evidence if item.subject} | {str(point.get("subject")) for point in data_points if point.get("subject")})
    metrics = sorted({item.metric_name for item in evidence if item.metric_name} | {str(point.get("metric_name")) for point in data_points if point.get("metric_name")})
    sources = sorted(
        {item.source.source_name for item in evidence if item.source and item.source.source_name}
        | {str(point.get("source_name")) for point in data_points if point.get("source_name")}
    )
    regions = sorted({item.region for item in evidence if item.region} | {str(point.get("region")) for point in data_points if point.get("region")})
    time_ranges = sorted({item.time_range for item in evidence if item.time_range} | {str(point.get("time_range")) for point in data_points if point.get("time_range")})
    units = sorted({item.unit for item in evidence if item.unit} | {str(point.get("unit")) for point in data_points if point.get("unit")})
    numeric_points = [point for point in data_points if point.get("numeric_value") is not None]
    profile = {
        "evidence_count": len(evidence),
        "data_point_count": len(data_points),
        "numeric_point_count": len(numeric_points),
        "subject_count": len(subjects),
        "source_count": len(sources),
        "subjects": subjects,
        "metrics": metrics,
        "sources": sources,
        "regions": regions,
        "time_ranges": time_ranges,
        "units": units,
        "has_mixed_units": len(units) > 1,
        "has_multiple_time_ranges": len(time_ranges) > 1,
    }
    if numeric_points:
        profile["max_point"] = chart_extreme_point(max(numeric_points, key=lambda point: float(point["numeric_value"])))
        profile["min_point"] = chart_extreme_point(min(numeric_points, key=lambda point: float(point["numeric_value"])))
    return profile


def chart_extreme_point(point: dict) -> dict:
    return {
        "label": point.get("label") or point.get("subject"),
        "value_text": point.get("value_text"),
        "numeric_value": point.get("numeric_value"),
        "unit": point.get("unit"),
        "time_range": point.get("time_range"),
        "source_name": point.get("source_name"),
    }


def chart_interpretation_summary(*, title: str, chart_type: str, profile: dict) -> str:
    data_point_count = int(profile.get("data_point_count") or 0)
    evidence_count = int(profile.get("evidence_count") or 0)
    subjects = profile.get("subjects") or []
    subject_text = "、".join(subjects[:3]) if subjects else "综合主题"
    chart_type_label = chart_type_name(chart_type)
    if data_point_count == 0:
        return f"{title} 暂无可解读数据点，需要补充证据后再形成图表判断。"
    if chart_type == "network":
        return f"{title} 基于 {evidence_count} 条证据连接 {len(subjects) or 1} 个主题，用于观察{subject_text}之间的关系。"
    if chart_type == "line":
        return f"{title} 基于 {data_point_count} 个数据点观察{subject_text}的变化，需要结合时间口径复核趋势含义。"
    if chart_type == "bar":
        return f"{title} 基于 {data_point_count} 个数据点对比{subject_text}，适合识别相对高低和集中度线索。"
    return f"{title} 汇总 {data_point_count} 个数据点和 {evidence_count} 条证据，作为{chart_type_label}型事实底稿。"


def chart_key_observations(*, title: str, chart_type: str, profile: dict) -> list[str]:
    observations = [
        f"当前图表绑定 {profile.get('evidence_count', 0)} 条证据，形成 {profile.get('data_point_count', 0)} 个数据点。",
    ]
    subjects = profile.get("subjects") or []
    if subjects:
        observations.append(f"证据主题覆盖 {join_preview(subjects)}。")
    time_ranges = profile.get("time_ranges") or []
    if time_ranges:
        observations.append(f"时间口径覆盖 {join_preview(time_ranges)}。")
    max_point = profile.get("max_point")
    min_point = profile.get("min_point")
    if isinstance(max_point, dict) and isinstance(min_point, dict):
        observations.append(f"最高数值来自 {point_label(max_point)}，最低数值来自 {point_label(min_point)}。")
    if chart_type == "network" and subjects:
        observations.append(f"关系图以 {join_preview(subjects, limit=4)} 为主要节点线索。")
    return observations[:4]


def chart_review_notes(*, chart_type: str, profile: dict) -> list[str]:
    notes = ["图表为规则生成草稿，正式使用前需回到原文复核定义、单位和时间范围。"]
    if profile.get("has_mixed_units"):
        notes.append("数据点存在多个单位，不宜直接比较绝对值。")
    if chart_type == "line" and not profile.get("has_multiple_time_ranges"):
        notes.append("趋势图当前时间口径较少，应补充多期数据或确认是否只是多指标对比。")
    if int(profile.get("numeric_point_count") or 0) < int(profile.get("data_point_count") or 0):
        notes.append("部分数据点缺少结构化数值，图表解读需结合文字证据。")
    if int(profile.get("source_count") or 0) <= 1:
        notes.append("来源覆盖较窄，建议补充不同发布方交叉验证。")
    return notes


def chart_type_name(chart_type: str) -> str:
    return {"table": "表格", "line": "折线图", "bar": "柱状图", "network": "关系图"}.get(chart_type, chart_type)


def join_preview(values: list[str], *, limit: int = 3) -> str:
    preview = values[:limit]
    suffix = f"等 {len(values)} 项" if len(values) > limit else ""
    return "、".join(preview) + suffix


def point_label(point: dict) -> str:
    label = str(point.get("label") or "-")
    value = point.get("value_text") or point.get("numeric_value")
    unit = point.get("unit")
    value_text = f"{value}{unit}" if value is not None and unit and str(unit) not in str(value) else str(value or "-")
    return f"{label}（{value_text}）"


def first_value(evidence: list[Evidence], field_name: str) -> str | None:
    for item in evidence:
        value = getattr(item, field_name)
        if value:
            return value
    return None


def write_chart_asset_files(task_id: UUID, draft: ReportDraft, suggestion: dict) -> dict:
    chart_id = safe_chart_id(str(suggestion["chart_id"]))
    chart_dir = resolve_storage_root() / "charts" / str(task_id) / f"draft-v{draft.version}"
    chart_dir.mkdir(parents=True, exist_ok=True)

    data_payload = chart_data_payload(draft, suggestion)
    data_content = json.dumps(data_payload, ensure_ascii=False, indent=2, sort_keys=True)
    svg_content = render_chart_svg(data_payload)
    svg_path = chart_dir / f"{chart_id}.svg"
    data_path = chart_dir / f"{chart_id}.json"
    svg_path.write_text(svg_content, encoding="utf-8")
    data_path.write_text(data_content, encoding="utf-8")
    return {
        "asset_path": str(svg_path),
        "data_path": str(data_path),
        "asset_checksum": sha256_text(svg_content),
        "data_checksum": sha256_text(data_content),
        "generated_at": utc_now_iso(),
        "asset_generator_version": CHART_ASSET_GENERATOR_VERSION,
    }


def chart_data_payload(draft: ReportDraft, suggestion: dict) -> dict:
    return {
        "chart_id": suggestion["chart_id"],
        "chart_type": suggestion["chart_type"],
        "title": suggestion["title"],
        "description": suggestion["description"],
        "draft_id": str(draft.draft_id),
        "draft_version": draft.version,
        "unit": suggestion.get("unit"),
        "region": suggestion.get("region"),
        "time_range": suggestion.get("time_range"),
        "report_template": suggestion.get("report_template") or draft.draft_metadata.get("report_template"),
        "data_points": suggestion.get("data_points") or [],
        "evidence_ids": suggestion.get("evidence_ids") or [],
        "interpretation": suggestion.get("interpretation") or {},
        "edit_revision": suggestion.get("edit_revision", 0),
        "last_edited_at": suggestion.get("last_edited_at"),
        "last_edited_by": suggestion.get("last_edited_by"),
        "edit_history": suggestion.get("edit_history") or [],
        "generator_version": CHART_ASSET_GENERATOR_VERSION,
    }


def chart_artifact_metadata(draft: ReportDraft, suggestion: dict, asset_metadata: dict, generator_version: str) -> dict:
    return {
        "draft_id": str(draft.draft_id),
        "version": draft.version,
        "chart_id": suggestion["chart_id"],
        "chart_type": suggestion["chart_type"],
        "title": suggestion["title"],
        "description": suggestion["description"],
        "evidence_ids": suggestion.get("evidence_ids", []),
        "data_points": suggestion.get("data_points", []),
        "interpretation": suggestion.get("interpretation") or {},
        "unit": suggestion.get("unit"),
        "region": suggestion.get("region"),
        "time_range": suggestion.get("time_range"),
        "report_template": suggestion.get("report_template") or draft.draft_metadata.get("report_template"),
        "edit_revision": suggestion.get("edit_revision", 0),
        "last_edited_at": suggestion.get("last_edited_at"),
        "last_edited_by": suggestion.get("last_edited_by"),
        "edit_history": suggestion.get("edit_history") or [],
        "generator_version": generator_version,
        **asset_metadata,
    }


def chart_suggestion_with_artifact(draft: ReportDraft, suggestion: dict, artifact: WorkspaceArtifact) -> dict:
    return {
        **suggestion,
        "status": "ready",
        "artifact_id": str(artifact.artifact_id),
        "asset_path": artifact.artifact_metadata.get("asset_path"),
        "data_path": artifact.artifact_metadata.get("data_path"),
        "asset_checksum": artifact.artifact_metadata.get("asset_checksum"),
        "data_checksum": artifact.artifact_metadata.get("data_checksum"),
        "preview_url": chart_asset_url(draft.task_id, draft.draft_id, suggestion["chart_id"], "svg"),
        "data_url": chart_asset_url(draft.task_id, draft.draft_id, suggestion["chart_id"], "data"),
        "generated_at": artifact.artifact_metadata.get("generated_at"),
    }


def find_chart_suggestion(draft: ReportDraft, chart_id: str) -> dict:
    for suggestion in draft.chart_suggestions:
        if suggestion.get("chart_id") == chart_id:
            return suggestion
    raise ReportDraftError("图表草稿不存在。", status_code=404)


def strip_chart_asset_fields(suggestion: dict) -> dict:
    return {key: value for key, value in suggestion.items() if key not in CHART_GENERATED_FIELDS}


def chart_asset_url(task_id: UUID, draft_id: UUID, chart_id: str, asset_kind: str) -> str:
    suffix = "data" if asset_kind == "data" else "svg"
    return f"/api/v1/research-tasks/{task_id}/drafts/{draft_id}/charts/{chart_id}/{suffix}"


def render_chart_svg(payload: dict) -> str:
    chart_type = payload.get("chart_type")
    if chart_type == "line":
        return render_line_chart_svg(payload)
    if chart_type == "bar":
        return render_bar_chart_svg(payload)
    if chart_type == "network":
        return render_network_chart_svg(payload)
    return render_table_chart_svg(payload)


def render_svg_shell(payload: dict, body: str) -> str:
    title = svg_text(str(payload.get("title") or "图表"), 48, 54, size=26, weight=700, color="#0f172a")
    subtitle_value = str(payload.get("description") or "")
    subtitle = svg_text(trim_sentence(subtitle_value, 92), 48, 86, size=14, color="#475569")
    footer = svg_text(
        f"数据来源：{len(payload.get('evidence_ids') or [])} 条证据 | 草稿 v{payload.get('draft_version')}",
        48,
        CHART_HEIGHT - 28,
        size=12,
        color="#64748b",
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{CHART_WIDTH}" height="{CHART_HEIGHT}" viewBox="0 0 {CHART_WIDTH} {CHART_HEIGHT}" role="img">
  <rect width="{CHART_WIDTH}" height="{CHART_HEIGHT}" fill="#f8fafc"/>
  <rect x="24" y="24" width="{CHART_WIDTH - 48}" height="{CHART_HEIGHT - 48}" rx="8" fill="#ffffff" stroke="#e2e8f0"/>
  {title}
  {subtitle}
  {body}
  {footer}
</svg>"""


def render_table_chart_svg(payload: dict) -> str:
    rows = list(payload.get("data_points") or [])[:8]
    y = 132
    body = [
        '<rect x="48" y="112" width="864" height="38" fill="#eff6ff" stroke="#bfdbfe"/>',
        svg_text("指标", 68, 137, size=13, weight=700, color="#1e3a8a"),
        svg_text("数值", 330, 137, size=13, weight=700, color="#1e3a8a"),
        svg_text("地区/时间", 500, 137, size=13, weight=700, color="#1e3a8a"),
        svg_text("来源", 690, 137, size=13, weight=700, color="#1e3a8a"),
    ]
    for index, row in enumerate(rows):
        y += 38
        fill = "#ffffff" if index % 2 == 0 else "#f8fafc"
        body.append(f'<rect x="48" y="{y - 24}" width="864" height="38" fill="{fill}" stroke="#e2e8f0"/>')
        body.append(svg_text(trim_sentence(str(row.get("label") or row.get("subject") or "-"), 28), 68, y, size=12, color="#334155"))
        body.append(svg_text(trim_sentence(str(row.get("value_text") or row.get("numeric_value") or "-"), 18), 330, y, size=12, color="#0f172a"))
        body.append(svg_text(trim_sentence(" / ".join(value for value in [row.get("region"), row.get("time_range")] if value) or "-", 22), 500, y, size=12, color="#334155"))
        body.append(svg_text(trim_sentence(str(row.get("source_name") or "-"), 28), 690, y, size=12, color="#64748b"))
    if not rows:
        body.append(svg_text("暂无可渲染数据点", 48, 180, size=14, color="#94a3b8"))
    return render_svg_shell(payload, "\n  ".join(body))


def render_line_chart_svg(payload: dict) -> str:
    points = numeric_chart_points(payload)
    if len(points) < 2:
        return render_table_chart_svg(payload)
    min_value, max_value = numeric_domain([point["value"] for point in points])
    plot = {"x": 76, "y": 126, "width": 812, "height": 306}
    coordinates = []
    for index, point in enumerate(points):
        x = plot["x"] + (plot["width"] * index / max(len(points) - 1, 1))
        y = plot["y"] + plot["height"] - ((point["value"] - min_value) / (max_value - min_value) * plot["height"])
        coordinates.append((x, y, point))
    path = " ".join(f"{'M' if index == 0 else 'L'} {x:.1f} {y:.1f}" for index, (x, y, _) in enumerate(coordinates))
    body = [
        chart_axes(plot),
        f'<path d="{path}" fill="none" stroke="#2563eb" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
    ]
    for x, y, point in coordinates:
        body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#2563eb"/>')
        body.append(svg_text(compact_axis_label(point["label"]), int(x), plot["y"] + plot["height"] + 28, size=11, color="#64748b", anchor="middle"))
        body.append(svg_text(format_number(point["value"]), int(x), int(y - 12), size=11, color="#0f172a", anchor="middle"))
    body.append(svg_text(format_number(max_value), 52, plot["y"] + 5, size=11, color="#64748b", anchor="end"))
    body.append(svg_text(format_number(min_value), 52, plot["y"] + plot["height"], size=11, color="#64748b", anchor="end"))
    return render_svg_shell(payload, "\n  ".join(body))


def render_bar_chart_svg(payload: dict) -> str:
    points = numeric_chart_points(payload)[:8]
    if not points:
        return render_table_chart_svg(payload)
    _, max_value = numeric_domain([0, *[point["value"] for point in points]])
    plot = {"x": 76, "y": 126, "width": 812, "height": 306}
    gap = 18
    bar_width = max((plot["width"] - gap * (len(points) - 1)) / len(points), 28)
    body = [chart_axes(plot)]
    for index, point in enumerate(points):
        height = point["value"] / max_value * plot["height"] if max_value else 0
        x = plot["x"] + index * (bar_width + gap)
        y = plot["y"] + plot["height"] - height
        body.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" height="{height:.1f}" rx="4" fill="#059669"/>')
        body.append(svg_text(format_number(point["value"]), int(x + bar_width / 2), int(y - 10), size=11, color="#0f172a", anchor="middle"))
        body.append(svg_text(compact_axis_label(point["label"]), int(x + bar_width / 2), plot["y"] + plot["height"] + 28, size=11, color="#64748b", anchor="middle"))
    return render_svg_shell(payload, "\n  ".join(body))


def render_network_chart_svg(payload: dict) -> str:
    rows = list(payload.get("data_points") or [])
    subjects = list(dict.fromkeys(str(row.get("subject") or "综合事实") for row in rows))[:6]
    if not subjects:
        subjects = ["来源", "证据", "报告"]
    center_x, center_y = CHART_WIDTH // 2, 286
    radius = 168
    body = [
        f'<circle cx="{center_x}" cy="{center_y}" r="54" fill="#eff6ff" stroke="#2563eb" stroke-width="2"/>',
        svg_text("行业结论", center_x, center_y + 5, size=15, weight=700, color="#1e3a8a", anchor="middle"),
    ]
    for index, subject in enumerate(subjects):
        angle = (2 * math.pi * index / len(subjects)) - (math.pi / 2)
        x = center_x + radius * math.cos(angle)
        y = center_y + radius * math.sin(angle)
        body.append(f'<line x1="{center_x}" y1="{center_y}" x2="{x:.1f}" y2="{y:.1f}" stroke="#cbd5e1" stroke-width="2"/>')
        body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="46" fill="#f8fafc" stroke="#94a3b8"/>')
        body.append(svg_text(trim_sentence(subject, 10), int(x), int(y + 5), size=13, weight=700, color="#334155", anchor="middle"))
    return render_svg_shell(payload, "\n  ".join(body))


def numeric_chart_points(payload: dict) -> list[dict]:
    result = []
    for index, row in enumerate(payload.get("data_points") or [], start=1):
        numeric_value = row.get("numeric_value")
        if numeric_value is None:
            continue
        label = str(row.get("time_range") or row.get("label") or row.get("subject") or index)
        result.append({"label": label, "value": float(numeric_value)})
    return result


def numeric_domain(values: list[float]) -> tuple[float, float]:
    min_value = min(values)
    max_value = max(values)
    if min_value == max_value:
        padding = abs(max_value) * 0.1 or 1
        return min_value - padding, max_value + padding
    padding = (max_value - min_value) * 0.08
    return min_value - padding, max_value + padding


def chart_axes(plot: dict) -> str:
    x = plot["x"]
    y = plot["y"]
    width = plot["width"]
    height = plot["height"]
    grid_lines = []
    for index in range(4):
        gy = y + height * index / 3
        grid_lines.append(f'<line x1="{x}" y1="{gy:.1f}" x2="{x + width}" y2="{gy:.1f}" stroke="#e2e8f0"/>')
    return "\n  ".join(
        [
            *grid_lines,
            f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y + height}" stroke="#94a3b8"/>',
            f'<line x1="{x}" y1="{y + height}" x2="{x + width}" y2="{y + height}" stroke="#94a3b8"/>',
        ]
    )


def svg_text(
    value: str,
    x: int,
    y: int,
    *,
    size: int,
    color: str,
    weight: int = 400,
    anchor: str = "start",
) -> str:
    return (
        f'<text x="{x}" y="{y}" font-family="Microsoft YaHei, Arial, sans-serif" font-size="{size}" '
        f'font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{xml_text(value)}</text>'
    )


def xml_text(value: object) -> str:
    return xml_escape(str(value), {'"': "&quot;", "'": "&apos;"})


def compact_axis_label(value: str) -> str:
    cleaned = re.sub(r"\s+", "", value)
    return cleaned if len(cleaned) <= 10 else f"{cleaned[:9]}…"


def format_number(value: float) -> str:
    return str(int(value)) if value.is_integer() else f"{value:.1f}"


def safe_chart_id(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_") or "chart"


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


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
    report_template = get_report_template(getattr(task, "report_template", None))
    lines = [
        f"# {title}",
        "",
        f"- 版本：v{version}",
        f"- 报告模板：{report_template.name}（{report_template.version}）",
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
            interpretation = chart.get("interpretation") or {}
            summary = interpretation.get("summary")
            if summary:
                lines.append(f"  - 解读：{summary}")
            for observation in (interpretation.get("key_observations") or [])[:2]:
                lines.append(f"  - 观察：{observation}")
            for note in (interpretation.get("review_notes") or [])[:1]:
                lines.append(f"  - 复核：{note}")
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
