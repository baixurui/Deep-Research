from __future__ import annotations

import hashlib
import json
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.models.citation_trace import CitationTrace
from app.models.enums import ExportFormat, ExportStatus, QualityReviewStatus, WorkspaceArtifactStatus, WorkspaceInitStatus
from app.models.evidence import Evidence
from app.models.export_record import ExportRecord
from app.models.human_review import HumanReview
from app.models.operation_log import OperationLog
from app.models.report_draft import ReportDraft
from app.models.research_task import ResearchTask
from app.models.review_record import ReviewRecord
from app.models.source import Source
from app.models.workspace_artifact import WorkspaceArtifact
from app.services.citation_trace_service import evidence_snapshot, source_snapshot
from app.services.source_ingestion_service import resolve_storage_root

EXPORT_GENERATOR_VERSION = "traceable_version_export_v1"


@dataclass(frozen=True)
class ExportOptions:
    export_format: ExportFormat = ExportFormat.MARKDOWN_ZIP
    require_quality_passed: bool = True
    include_citations: bool = True
    include_quality_review: bool = True
    include_human_review: bool = True
    include_evidence: bool = True
    include_sources: bool = True


@dataclass(frozen=True)
class ReportExportSummary:
    task_id: UUID
    draft_id: UUID
    created: bool
    export: ExportRecord


class ReportExportError(RuntimeError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class ReportExportService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_exports(self, task_id: UUID, draft_id: UUID) -> list[ExportRecord]:
        self._get_task(task_id)
        self._get_draft(task_id, draft_id)
        return list(
            self.session.scalars(
                select(ExportRecord).where(ExportRecord.task_id == task_id, ExportRecord.draft_id == draft_id).order_by(desc(ExportRecord.created_at))
            ).all()
        )

    def get_latest_export(self, task_id: UUID) -> ReportExportSummary:
        self._get_task(task_id)
        export = self.session.scalars(select(ExportRecord).where(ExportRecord.task_id == task_id).order_by(desc(ExportRecord.created_at))).first()
        if export is None:
            raise ReportExportError("暂无版本导出记录，请先创建导出包。", status_code=404)
        return ReportExportSummary(task_id=task_id, draft_id=export.draft_id, created=False, export=export)

    def get_export(self, task_id: UUID, export_id: UUID) -> ExportRecord:
        self._get_task(task_id)
        export = self.session.get(ExportRecord, export_id)
        if export is None or export.task_id != task_id:
            raise ReportExportError("未找到版本导出记录。", status_code=404)
        return export

    def create_export(self, task_id: UUID, draft_id: UUID, *, options: ExportOptions, created_by: str = "local-user") -> ReportExportSummary:
        task = self._get_ready_task(task_id)
        draft = self._get_draft(task_id, draft_id)
        if options.export_format != ExportFormat.MARKDOWN_ZIP:
            raise ReportExportError("暂不支持该导出格式。", status_code=400)

        quality_review = self._latest_quality_review(task_id, draft.draft_id)
        if options.require_quality_passed:
            if quality_review is None:
                raise ReportExportError("正式导出前需要先运行质量门禁并通过。", status_code=409)
            if quality_review.status != QualityReviewStatus.PASSED:
                raise ReportExportError("正式导出被质量门禁拦截：最新质量门禁未通过。", status_code=409)

        traces = self._load_citation_traces(draft.draft_id)
        human_review = self._latest_human_review_for_draft(task_id, draft.draft_id)
        evidence = self._load_evidence_for_export(task_id, draft, traces)
        sources = self._load_sources_for_export(task_id, traces, evidence)
        export_id = uuid4()
        created_at = utc_now_iso()
        package_path = self._package_path(task_id, draft.version, export_id)

        manifest = build_manifest(
            export_id=export_id,
            task=task,
            draft=draft,
            quality_review=quality_review,
            human_review=human_review,
            traces=traces,
            evidence=evidence,
            sources=sources,
            options=options,
            created_by=created_by,
            created_at=created_at,
        )
        files = build_zip_files(
            task=task,
            draft=draft,
            manifest=manifest,
            traces=traces if options.include_citations else [],
            quality_review=quality_review if options.include_quality_review else None,
            human_review=human_review if options.include_human_review else None,
            evidence=evidence if options.include_evidence else [],
            sources=sources if options.include_sources else [],
        )
        package_path.parent.mkdir(parents=True, exist_ok=True)
        write_zip_package(package_path, files)
        package_size = package_path.stat().st_size
        package_checksum = sha256_file(package_path)
        included_artifacts = included_artifact_entries(files)

        export = ExportRecord(
            export_id=export_id,
            workspace=task.workspace,
            task=task,
            draft=draft,
            quality_review=quality_review,
            human_review=human_review,
            status=ExportStatus.READY,
            export_format=options.export_format,
            package_path=str(package_path),
            package_size_bytes=package_size,
            package_checksum=package_checksum,
            manifest=manifest,
            included_artifacts=included_artifacts,
            export_metadata={
                "generator_version": EXPORT_GENERATOR_VERSION,
                "created_at": created_at,
                "options": export_options_dict(options),
                "file_count": len(files),
                "formal_export": options.require_quality_passed,
            },
            created_by=created_by,
        )
        self.session.add(export)
        self.session.flush()

        artifact = self._write_export_artifact(task, draft, export)
        self._write_operation_log(task, draft, export, artifact, created_by)
        self.session.commit()
        return ReportExportSummary(task_id=task_id, draft_id=draft.draft_id, created=True, export=export)

    def _get_task(self, task_id: UUID) -> ResearchTask:
        task = self.session.get(ResearchTask, task_id)
        if task is None:
            raise ReportExportError("未找到研究任务。", status_code=404)
        return task

    def _get_ready_task(self, task_id: UUID) -> ResearchTask:
        task = self._get_task(task_id)
        if task.workspace is None:
            raise ReportExportError("共享工作区尚未初始化，请先确认研究计划。", status_code=409)
        if task.workspace.init_status != WorkspaceInitStatus.READY:
            raise ReportExportError("共享工作区尚未就绪，请稍后重试或检查任务详情。", status_code=409)
        return task

    def _get_draft(self, task_id: UUID, draft_id: UUID) -> ReportDraft:
        draft = self.session.get(ReportDraft, draft_id)
        if draft is None or draft.task_id != task_id:
            raise ReportExportError("报告草稿不存在。", status_code=404)
        return draft

    def _latest_quality_review(self, task_id: UUID, draft_id: UUID) -> ReviewRecord | None:
        return self.session.scalars(
            select(ReviewRecord)
            .where(ReviewRecord.task_id == task_id, ReviewRecord.draft_id == draft_id)
            .order_by(desc(ReviewRecord.created_at), desc(ReviewRecord.updated_at))
        ).first()

    def _latest_human_review_for_draft(self, task_id: UUID, draft_id: UUID) -> HumanReview | None:
        result_revision = self.session.scalars(
            select(HumanReview)
            .where(HumanReview.task_id == task_id, HumanReview.result_draft_id == draft_id)
            .order_by(desc(HumanReview.created_at), desc(HumanReview.updated_at))
        ).first()
        if result_revision is not None:
            return result_revision
        return self.session.scalars(
            select(HumanReview)
            .where(HumanReview.task_id == task_id, or_(HumanReview.source_draft_id == draft_id, HumanReview.result_draft_id == draft_id))
            .order_by(desc(HumanReview.created_at), desc(HumanReview.updated_at))
        ).first()

    def _load_citation_traces(self, draft_id: UUID) -> list[CitationTrace]:
        return list(
            self.session.scalars(
                select(CitationTrace).where(CitationTrace.draft_id == draft_id).order_by(CitationTrace.sort_order, CitationTrace.citation_label)
            ).all()
        )

    def _load_evidence_for_export(self, task_id: UUID, draft: ReportDraft, traces: list[CitationTrace]) -> list[Evidence]:
        evidence_ids = dedupe_uuid_strings(
            [
                *[str(evidence_id) for evidence_id in draft.evidence_ids],
                *[str(trace.evidence_id) for trace in traces if trace.evidence_id is not None],
                *[
                    str(evidence_id)
                    for section in draft.sections
                    for evidence_id in section.get("evidence_ids", [])
                ],
                *[
                    str(evidence_id)
                    for section in draft.sections
                    for claim in section.get("claims", [])
                    for evidence_id in claim.get("evidence_ids", [])
                ],
            ]
        )
        if not evidence_ids:
            return []
        statement = select(Evidence).where(Evidence.task_id == task_id, Evidence.evidence_id.in_([UUID(evidence_id) for evidence_id in evidence_ids]))
        evidence_by_id = {str(item.evidence_id): item for item in self.session.scalars(statement).all()}
        return [evidence_by_id[evidence_id] for evidence_id in evidence_ids if evidence_id in evidence_by_id]

    def _load_sources_for_export(self, task_id: UUID, traces: list[CitationTrace], evidence: list[Evidence]) -> list[Source]:
        source_ids = dedupe_uuid_strings(
            [
                *[str(trace.source_id) for trace in traces if trace.source_id is not None],
                *[str(item.source_id) for item in evidence if item.source_id is not None],
            ]
        )
        if not source_ids:
            return []
        statement = select(Source).where(Source.task_id == task_id, Source.source_id.in_([UUID(source_id) for source_id in source_ids]))
        source_by_id = {str(item.source_id): item for item in self.session.scalars(statement).all()}
        return [source_by_id[source_id] for source_id in source_ids if source_id in source_by_id]

    def _package_path(self, task_id: UUID, draft_version: int, export_id: UUID) -> Path:
        return resolve_storage_root() / "exports" / str(task_id) / f"report-v{draft_version}-{export_id}.zip"

    def _write_export_artifact(self, task: ResearchTask, draft: ReportDraft, export: ExportRecord) -> WorkspaceArtifact:
        artifact = WorkspaceArtifact(
            workspace=task.workspace,
            task=task,
            artifact_type="version_export_package",
            owner_agent_id="LeadWriter",
            status=WorkspaceArtifactStatus.READY,
            artifact_metadata={
                "export_id": str(export.export_id),
                "draft_id": str(draft.draft_id),
                "draft_version": draft.version,
                "quality_review_id": str(export.quality_review_id) if export.quality_review_id else None,
                "human_review_id": str(export.human_review_id) if export.human_review_id else None,
                "package_path": export.package_path,
                "package_size_bytes": export.package_size_bytes,
                "package_checksum": export.package_checksum,
                "export_format": export.export_format.value,
                "generator_version": EXPORT_GENERATOR_VERSION,
            },
        )
        self.session.add(artifact)
        self.session.flush()
        return artifact

    def _write_operation_log(
        self,
        task: ResearchTask,
        draft: ReportDraft,
        export: ExportRecord,
        artifact: WorkspaceArtifact,
        actor_id: str,
    ) -> None:
        self.session.add(
            OperationLog(
                task=task,
                actor_id=actor_id,
                action="version_export_created",
                target_type="report_draft",
                target_id=str(draft.draft_id),
                details={
                    "artifact_id": str(artifact.artifact_id),
                    "export_id": str(export.export_id),
                    "draft_version": draft.version,
                    "quality_review_id": str(export.quality_review_id) if export.quality_review_id else None,
                    "human_review_id": str(export.human_review_id) if export.human_review_id else None,
                    "package_path": export.package_path,
                    "package_size_bytes": export.package_size_bytes,
                    "package_checksum": export.package_checksum,
                    "generator_version": EXPORT_GENERATOR_VERSION,
                },
            )
        )


def build_manifest(
    *,
    export_id: UUID,
    task: ResearchTask,
    draft: ReportDraft,
    quality_review: ReviewRecord | None,
    human_review: HumanReview | None,
    traces: list[CitationTrace],
    evidence: list[Evidence],
    sources: list[Source],
    options: ExportOptions,
    created_by: str,
    created_at: str,
) -> dict:
    quality_passed = quality_review is not None and quality_review.status == QualityReviewStatus.PASSED
    return {
        "manifest_version": "f9_version_export_manifest_v1",
        "generator_version": EXPORT_GENERATOR_VERSION,
        "export_id": str(export_id),
        "created_at": created_at,
        "created_by": created_by,
        "formal_export": options.require_quality_passed,
        "task": task_snapshot(task),
        "workspace": {"workspace_id": str(task.workspace.workspace_id) if task.workspace else None},
        "draft": draft_snapshot(draft),
        "quality_gate": {
            "required": options.require_quality_passed,
            "passed": quality_passed,
            "included": options.include_quality_review and quality_review is not None,
            "review_id": str(quality_review.review_id) if quality_review else None,
            "status": quality_review.status.value if quality_review else None,
            "score": quality_review.score if quality_review else None,
            "created_at": iso_or_none(quality_review.created_at) if quality_review else None,
        },
        "human_review": {
            "included": options.include_human_review and human_review is not None,
            "revision_id": str(human_review.revision_id) if human_review else None,
            "status": human_review.status.value if human_review else None,
            "revision_mode": human_review.revision_mode.value if human_review else None,
            "result_draft_id": str(human_review.result_draft_id) if human_review and human_review.result_draft_id else None,
        },
        "provenance_counts": {
            "citation_count": len(traces) if options.include_citations else 0,
            "evidence_count": len(evidence) if options.include_evidence else 0,
            "source_count": len(sources) if options.include_sources else 0,
        },
        "options": export_options_dict(options),
    }


def build_zip_files(
    *,
    task: ResearchTask,
    draft: ReportDraft,
    manifest: dict,
    traces: list[CitationTrace],
    quality_review: ReviewRecord | None,
    human_review: HumanReview | None,
    evidence: list[Evidence],
    sources: list[Source],
) -> dict[str, str]:
    files = {
        "report.md": draft.markdown,
        "manifest.json": json_dump(manifest),
        "draft.json": json_dump(draft_snapshot(draft)),
        "task.json": json_dump(task_snapshot(task)),
    }
    if traces:
        files["citations.json"] = json_dump([citation_snapshot(trace) for trace in traces])
    if quality_review is not None:
        files["quality-review.json"] = json_dump(quality_review_snapshot(quality_review))
    if human_review is not None:
        files["human-review.json"] = json_dump(human_review_snapshot(human_review))
    if evidence:
        files["evidence.json"] = json_dump([evidence_snapshot(item) for item in evidence])
    if sources:
        files["sources.json"] = json_dump([source_snapshot(item) for item in sources])
    return files


def write_zip_package(path: Path, files: dict[str, str]) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def included_artifact_entries(files: dict[str, str]) -> list[dict]:
    return [{"path": name, "kind": artifact_kind_for_file(name), "size_bytes": len(content.encode("utf-8"))} for name, content in files.items()]


def artifact_kind_for_file(name: str) -> str:
    return {
        "report.md": "report_markdown",
        "manifest.json": "export_manifest",
        "draft.json": "draft_snapshot",
        "task.json": "task_snapshot",
        "citations.json": "citation_trace_snapshot",
        "quality-review.json": "quality_review_snapshot",
        "human-review.json": "human_review_snapshot",
        "evidence.json": "evidence_snapshot",
        "sources.json": "source_snapshot",
    }.get(name, "export_file")


def task_snapshot(task: ResearchTask) -> dict:
    return {
        "task_id": str(task.task_id),
        "industry_name": task.industry_name,
        "region": task.region,
        "time_range": task.time_range,
        "research_goal": task.research_goal,
        "target_audience": task.target_audience,
        "exclusion_scope": task.exclusion_scope,
        "status": task.status.value,
        "created_by": task.created_by,
        "created_at": iso_or_none(task.created_at),
        "updated_at": iso_or_none(task.updated_at),
    }


def draft_snapshot(draft: ReportDraft) -> dict:
    return {
        "draft_id": str(draft.draft_id),
        "workspace_id": str(draft.workspace_id),
        "task_id": str(draft.task_id),
        "version": draft.version,
        "title": draft.title,
        "status": draft.status.value,
        "sections": draft.sections,
        "evidence_ids": [str(evidence_id) for evidence_id in draft.evidence_ids],
        "chart_suggestions": draft.chart_suggestions,
        "coverage": draft.coverage,
        "metadata": draft.draft_metadata,
        "created_by": draft.created_by,
        "created_at": iso_or_none(draft.created_at),
        "updated_at": iso_or_none(draft.updated_at),
    }


def citation_snapshot(trace: CitationTrace) -> dict:
    return {
        "citation_id": str(trace.citation_id),
        "workspace_id": str(trace.workspace_id),
        "task_id": str(trace.task_id),
        "draft_id": str(trace.draft_id),
        "evidence_id": str(trace.evidence_id) if trace.evidence_id else None,
        "source_id": str(trace.source_id) if trace.source_id else None,
        "citation_key": trace.citation_key,
        "citation_label": trace.citation_label,
        "section_id": trace.section_id,
        "section_title": trace.section_title,
        "claim_id": trace.claim_id,
        "claim_type": trace.claim_type,
        "claim_text": trace.claim_text,
        "claim_status": trace.claim_status,
        "support_status": trace.support_status.value,
        "support_score": trace.support_score,
        "support_reason": trace.support_reason,
        "quote_excerpt": trace.quote_excerpt,
        "source_location": trace.source_location,
        "source_name": trace.source_name,
        "source_url": trace.source_url,
        "source_snapshot": trace.source_snapshot,
        "evidence_snapshot": trace.evidence_snapshot,
        "metadata": trace.trace_metadata,
        "sort_order": trace.sort_order,
        "created_by": trace.created_by,
        "created_at": iso_or_none(trace.created_at),
        "updated_at": iso_or_none(trace.updated_at),
    }


def quality_review_snapshot(review: ReviewRecord) -> dict:
    return {
        "review_id": str(review.review_id),
        "workspace_id": str(review.workspace_id),
        "task_id": str(review.task_id),
        "draft_id": str(review.draft_id),
        "status": review.status.value,
        "score": review.score,
        "decision_reason": review.decision_reason,
        "citation_coverage_percent": review.citation_coverage_percent,
        "direct_support_percent": review.direct_support_percent,
        "weak_support_percent": review.weak_support_percent,
        "claim_count": review.claim_count,
        "citation_count": review.citation_count,
        "blocker_count": review.blocker_count,
        "warning_count": review.warning_count,
        "input_fingerprint": review.input_fingerprint,
        "thresholds": review.thresholds,
        "checks": review.checks,
        "findings": review.findings,
        "section_reviews": review.section_reviews,
        "required_actions": review.required_actions,
        "metadata": review.review_metadata,
        "created_by": review.created_by,
        "created_at": iso_or_none(review.created_at),
        "updated_at": iso_or_none(review.updated_at),
    }


def human_review_snapshot(review: HumanReview) -> dict:
    return {
        "revision_id": str(review.revision_id),
        "workspace_id": str(review.workspace_id),
        "task_id": str(review.task_id),
        "source_draft_id": str(review.source_draft_id),
        "result_draft_id": str(review.result_draft_id) if review.result_draft_id else None,
        "quality_review_id": str(review.quality_review_id) if review.quality_review_id else None,
        "status": review.status.value,
        "revision_mode": review.revision_mode.value,
        "reviewer_id": review.reviewer_id,
        "section_id": review.section_id,
        "instruction": review.instruction,
        "original_section_snapshot": review.original_section_snapshot,
        "revised_section_snapshot": review.revised_section_snapshot,
        "required_actions_snapshot": review.required_actions_snapshot,
        "markdown_patch": review.markdown_patch,
        "change_summary": review.change_summary,
        "metadata": review.review_metadata,
        "created_by": review.created_by,
        "created_at": iso_or_none(review.created_at),
        "updated_at": iso_or_none(review.updated_at),
    }


def export_options_dict(options: ExportOptions) -> dict:
    return {
        "export_format": options.export_format.value,
        "require_quality_passed": options.require_quality_passed,
        "include_citations": options.include_citations,
        "include_quality_review": options.include_quality_review,
        "include_human_review": options.include_human_review,
        "include_evidence": options.include_evidence,
        "include_sources": options.include_sources,
    }


def dedupe_uuid_strings(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        try:
            normalized = str(UUID(str(value)))
        except (TypeError, ValueError):
            continue
        if normalized not in seen:
            seen.add(normalized)
            result.append(normalized)
    return result


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, default=str)


def iso_or_none(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
