from __future__ import annotations

import hashlib
import json
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4
from xml.sax.saxutils import escape as xml_escape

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
from app.services.agent_run_service import AgentRunService
from app.services.citation_trace_service import evidence_snapshot, source_snapshot
from app.services.evidence_map_service import EvidenceMapResult, EvidenceMapService
from app.services.knowledge_graph_service import KnowledgeGraphResult, KnowledgeGraphService, build_knowledge_graph_svg, knowledge_graph_snapshot
from app.services.source_ingestion_service import resolve_storage_root

EXPORT_GENERATOR_VERSION = "traceable_version_export_v2"
SUPPORTED_EXPORT_FORMATS = {ExportFormat.MARKDOWN_ZIP, ExportFormat.DOCX_ZIP, ExportFormat.PDF_ZIP, ExportFormat.PPTX_ZIP}
ExportFileContent = str | bytes
PDF_PAGE_WIDTH = 595
PDF_PAGE_HEIGHT = 842
PDF_MARGIN_X = 50
PDF_START_Y = 790
PDF_LINE_HEIGHT = 14
PDF_LINES_PER_PAGE = 52
PDF_LINE_CHAR_LIMIT = 42
PPTX_SLIDE_WIDTH = 12192000
PPTX_SLIDE_HEIGHT = 6858000
PPTX_MAX_SECTION_SLIDES = 8
PPTX_MAX_BULLETS_PER_SLIDE = 5
PPTX_BULLET_CHAR_LIMIT = 96


@dataclass(frozen=True)
class ExportOptions:
    export_format: ExportFormat = ExportFormat.MARKDOWN_ZIP
    require_quality_passed: bool = True
    include_citations: bool = True
    include_quality_review: bool = True
    include_human_review: bool = True
    include_evidence: bool = True
    include_sources: bool = True
    include_evidence_map: bool = True
    include_knowledge_graph: bool = True


@dataclass(frozen=True)
class ReportExportSummary:
    task_id: UUID
    draft_id: UUID
    created: bool
    export: ExportRecord


@dataclass(frozen=True)
class PresentationSlide:
    title: str
    bullets: list[str]
    subtitle: str | None = None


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
        if options.export_format not in SUPPORTED_EXPORT_FORMATS:
            AgentRunService(self.session).record(
                task=task,
                agent_id="LeadWriter",
                input_summary=report_export_input_summary(task_id=task_id, draft_id=draft_id, options=options, created_by=created_by),
                output_summary={"action": "report_export", "export_format": options.export_format.value},
                status="failed",
                failure_reason="暂不支持该导出格式。",
            )
            self.session.commit()
            raise ReportExportError("暂不支持该导出格式。", status_code=400)

        quality_review = self._latest_quality_review(task_id, draft.draft_id)
        if options.require_quality_passed:
            if quality_review is None:
                AgentRunService(self.session).record(
                    task=task,
                    agent_id="LeadWriter",
                    input_summary=report_export_input_summary(task_id=task_id, draft_id=draft_id, options=options, created_by=created_by),
                    output_summary={"action": "report_export", "export_format": options.export_format.value, "quality_review_required": True},
                    status="failed",
                    failure_reason="正式导出前需要先运行质量门禁并通过。",
                    handoff_to="CriticMaster",
                )
                self.session.commit()
                raise ReportExportError("正式导出前需要先运行质量门禁并通过。", status_code=409)
            if quality_review.status != QualityReviewStatus.PASSED:
                AgentRunService(self.session).record(
                    task=task,
                    agent_id="LeadWriter",
                    input_summary=report_export_input_summary(task_id=task_id, draft_id=draft_id, options=options, created_by=created_by),
                    output_summary={
                        "action": "report_export",
                        "export_format": options.export_format.value,
                        "quality_review_id": str(quality_review.review_id),
                        "quality_review_status": quality_review.status.value,
                    },
                    status="failed",
                    failure_reason="正式导出被质量门禁拦截：最新质量门禁未通过。",
                    handoff_to="CriticMaster",
                )
                self.session.commit()
                raise ReportExportError("正式导出被质量门禁拦截：最新质量门禁未通过。", status_code=409)

        traces = self._load_citation_traces(draft.draft_id)
        human_review = self._latest_human_review_for_draft(task_id, draft.draft_id)
        evidence = self._load_evidence_for_export(task_id, draft, traces)
        sources = self._load_sources_for_export(task_id, traces, evidence)
        evidence_map = EvidenceMapService(self.session).get_map(task_id, draft.draft_id)
        knowledge_graph = KnowledgeGraphService(self.session).get_graph(task_id, draft.draft_id)
        export_id = uuid4()
        created_at = utc_now_iso()
        package_path = self._package_path(task_id, draft.version, export_id, options.export_format)

        manifest = build_manifest(
            export_id=export_id,
            task=task,
            draft=draft,
            quality_review=quality_review,
            human_review=human_review,
            traces=traces,
            evidence=evidence,
            sources=sources,
            evidence_map=evidence_map,
            knowledge_graph=knowledge_graph,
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
            evidence_map=evidence_map if options.include_evidence_map else None,
            knowledge_graph=knowledge_graph,
            options=options,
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
        AgentRunService(self.session).record(
            task=task,
            agent_id="LeadWriter",
            input_summary=report_export_input_summary(task_id=task_id, draft_id=draft_id, options=options, created_by=created_by),
            output_summary={
                "action": "report_export",
                "export_id": str(export.export_id),
                "artifact_id": str(artifact.artifact_id),
                "export_format": export.export_format.value,
                "package_size_bytes": export.package_size_bytes,
                "package_checksum": export.package_checksum,
                "included_artifact_count": len(export.included_artifacts),
                "quality_review_id": str(export.quality_review_id) if export.quality_review_id else None,
                "human_review_id": str(export.human_review_id) if export.human_review_id else None,
                "generator_version": EXPORT_GENERATOR_VERSION,
            },
            status="succeeded",
        )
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

    def _package_path(self, task_id: UUID, draft_version: int, export_id: UUID, export_format: ExportFormat) -> Path:
        filename = f"report-v{draft_version}-{export_id}.zip"
        if export_format == ExportFormat.DOCX_ZIP:
            filename = f"report-v{draft_version}-docx-{export_id}.zip"
        elif export_format == ExportFormat.PDF_ZIP:
            filename = f"report-v{draft_version}-pdf-{export_id}.zip"
        elif export_format == ExportFormat.PPTX_ZIP:
            filename = f"report-v{draft_version}-pptx-{export_id}.zip"
        return resolve_storage_root() / "exports" / str(task_id) / filename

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


def report_export_input_summary(*, task_id: UUID, draft_id: UUID, options: ExportOptions, created_by: str) -> dict:
    return {
        "action": "report_export",
        "task_id": str(task_id),
        "draft_id": str(draft_id),
        "created_by": created_by,
        "options": export_options_dict(options),
    }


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
    evidence_map: EvidenceMapResult,
    knowledge_graph: KnowledgeGraphResult,
    options: ExportOptions,
    created_by: str,
    created_at: str,
) -> dict:
    quality_passed = quality_review is not None and quality_review.status == QualityReviewStatus.PASSED
    chart_interpretations = chart_interpretation_manifest_entries(draft.chart_suggestions or [])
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
            "evidence_map_node_count": evidence_map.summary["node_count"] if options.include_evidence_map else 0,
            "evidence_map_edge_count": evidence_map.summary["edge_count"] if options.include_evidence_map else 0,
            "knowledge_graph_node_count": knowledge_graph.summary["node_count"] if options.include_knowledge_graph else 0,
            "knowledge_graph_edge_count": knowledge_graph.summary["edge_count"] if options.include_knowledge_graph else 0,
            "knowledge_graph_triple_count": knowledge_graph.summary["triple_count"] if options.include_knowledge_graph else 0,
            "knowledge_graph_entity_count": knowledge_graph.summary["entity_count"] if options.include_knowledge_graph else 0,
            "knowledge_graph_relation_count": knowledge_graph.summary["relation_count"] if options.include_knowledge_graph else 0,
            "chart_interpretation_count": len(chart_interpretations),
        },
        "chart_interpretations": chart_interpretations,
        "evidence_map": {
            "included": options.include_evidence_map,
            "node_count": evidence_map.summary["node_count"],
            "edge_count": evidence_map.summary["edge_count"],
            "citation_coverage_percent": evidence_map.summary["citation_coverage_percent"],
            "direct_support_percent": evidence_map.summary["direct_support_percent"],
        },
        "knowledge_graph": {
            "included": options.include_knowledge_graph,
            "draft_id": str(knowledge_graph.draft_id),
            "node_count": knowledge_graph.summary["node_count"],
            "edge_count": knowledge_graph.summary["edge_count"],
            "triple_count": knowledge_graph.summary["triple_count"],
            "entity_count": knowledge_graph.summary["entity_count"],
            "relation_count": knowledge_graph.summary["relation_count"],
            "citation_coverage_percent": knowledge_graph.summary["citation_coverage_percent"],
            "direct_support_percent": knowledge_graph.summary["direct_support_percent"],
        },
        "deliverables": deliverables_for_export_format(options.export_format),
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
    evidence_map: EvidenceMapResult | None,
    knowledge_graph: KnowledgeGraphResult,
    options: ExportOptions,
) -> dict[str, ExportFileContent]:
    files: dict[str, ExportFileContent] = {
        "report.md": draft.markdown,
        "manifest.json": json_dump(manifest),
        "draft.json": json_dump(draft_snapshot(draft)),
        "task.json": json_dump(task_snapshot(task)),
    }
    if options.export_format == ExportFormat.DOCX_ZIP:
        files["report.docx"] = build_docx_report(task=task, draft=draft, created_at=manifest["created_at"])
    elif options.export_format == ExportFormat.PDF_ZIP:
        files["report.pdf"] = build_pdf_report(task=task, draft=draft, created_at=manifest["created_at"])
    elif options.export_format == ExportFormat.PPTX_ZIP:
        files["report.pptx"] = build_pptx_report(task=task, draft=draft, created_at=manifest["created_at"])
    files.update(chart_asset_export_files(draft))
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
    if evidence_map is not None:
        evidence_map_data = evidence_map_snapshot(evidence_map)
        files["evidence-map.json"] = json_dump(evidence_map_data)
        files["evidence-map.svg"] = build_evidence_map_svg(evidence_map)
    if options.include_knowledge_graph:
        knowledge_graph_data = knowledge_graph_snapshot(knowledge_graph)
        files["knowledge-graph.json"] = json_dump(knowledge_graph_data)
        files["knowledge-graph.svg"] = build_knowledge_graph_svg(knowledge_graph)
    return files


def write_zip_package(path: Path, files: dict[str, ExportFileContent]) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def included_artifact_entries(files: dict[str, ExportFileContent]) -> list[dict]:
    return [{"path": name, "kind": artifact_kind_for_file(name), "size_bytes": export_file_size(content)} for name, content in files.items()]


def export_file_size(content: ExportFileContent) -> int:
    return len(content) if isinstance(content, bytes) else len(content.encode("utf-8"))


def artifact_kind_for_file(name: str) -> str:
    if name.startswith("charts/") and name.endswith(".svg"):
        return "chart_svg"
    if name.startswith("charts/") and name.endswith(".json"):
        return "chart_data"
    return {
        "report.md": "report_markdown",
        "report.docx": "report_docx",
        "report.pdf": "report_pdf",
        "report.pptx": "report_pptx",
        "manifest.json": "export_manifest",
        "draft.json": "draft_snapshot",
        "task.json": "task_snapshot",
        "citations.json": "citation_trace_snapshot",
        "quality-review.json": "quality_review_snapshot",
        "human-review.json": "human_review_snapshot",
        "evidence.json": "evidence_snapshot",
        "sources.json": "source_snapshot",
        "evidence-map.json": "evidence_map_snapshot",
        "evidence-map.svg": "evidence_map_svg",
        "knowledge-graph.json": "knowledge_graph_snapshot",
        "knowledge-graph.svg": "knowledge_graph_svg",
    }.get(name, "export_file")


def deliverables_for_export_format(export_format: ExportFormat) -> list[dict]:
    if export_format == ExportFormat.DOCX_ZIP:
        return [
            {"path": "report.docx", "kind": "report_docx", "description": "可直接打开的 DOCX 发布稿。"},
            {"path": "report.md", "kind": "report_markdown", "description": "与 DOCX 同源的 Markdown 正文。"},
        ]
    if export_format == ExportFormat.PDF_ZIP:
        return [
            {"path": "report.pdf", "kind": "report_pdf", "description": "可直接阅读和转发的 PDF 发布稿。"},
            {"path": "report.md", "kind": "report_markdown", "description": "与 PDF 同源的 Markdown 正文。"},
        ]
    if export_format == ExportFormat.PPTX_ZIP:
        return [
            {"path": "report.pptx", "kind": "report_pptx", "description": "可直接打开和编辑的 PPTX 汇报稿。"},
            {"path": "report.md", "kind": "report_markdown", "description": "与 PPTX 同源的 Markdown 正文。"},
        ]
    return [{"path": "report.md", "kind": "report_markdown", "description": "Markdown 报告正文。"}]


def chart_asset_export_files(draft: ReportDraft) -> dict[str, ExportFileContent]:
    files: dict[str, ExportFileContent] = {}
    seen_names: set[str] = set()
    storage_root = resolve_storage_root().resolve()
    for suggestion in draft.chart_suggestions:
        chart_id = str(suggestion.get("chart_id") or "chart")
        safe_chart_id = re.sub(r"[^a-zA-Z0-9_-]+", "_", chart_id).strip("_") or "chart"
        for source_key, extension in (("asset_path", "svg"), ("data_path", "json")):
            path_value = suggestion.get(source_key)
            if not path_value:
                continue
            path = Path(str(path_value))
            resolved_path = path.resolve()
            if not resolved_path.is_relative_to(storage_root) or not resolved_path.exists() or not resolved_path.is_file():
                continue
            archive_name = f"charts/{safe_chart_id}.{extension}"
            if archive_name in seen_names:
                continue
            seen_names.add(archive_name)
            files[archive_name] = resolved_path.read_bytes()
    return files


def build_evidence_map_svg(evidence_map: EvidenceMapResult) -> str:
    lane_x = {"section": 70, "claim": 290, "evidence": 510, "source_gap": 730}
    lane_labels = {"section": "Section", "claim": "Claim", "evidence": "Evidence", "source_gap": "Source / Gap"}
    node_width = 160
    node_height = 54
    row_gap = 82
    positioned = []
    lane_counts: dict[str, int] = {}
    for node in evidence_map.nodes:
        lane = "source_gap" if node.node_type in {"source", "gap"} else node.node_type
        index = lane_counts.get(lane, 0)
        lane_counts[lane] = index + 1
        positioned.append((node, lane_x.get(lane, 70), 58 + index * row_gap))
    node_by_id = {node.node_id: (node, x, y) for node, x, y in positioned}
    height = max(360, max((y + node_height + 48 for _, _, y in positioned), default=360))
    width = 930

    lane_markup = "\n".join(
        f'<text x="{x}" y="28" fill="#64748b" font-size="12" font-weight="700">{xml_text(label)}</text>'
        f'<line x1="{x - 14}" y1="40" x2="{x - 14}" y2="{height - 24}" stroke="#e2e8f0" stroke-width="1"/>'
        for lane, x in lane_x.items()
        for label in [lane_labels[lane]]
    )
    edge_markup = []
    for edge in evidence_map.edges:
        source = node_by_id.get(edge.source_node_id)
        target = node_by_id.get(edge.target_node_id)
        if source is None or target is None:
            continue
        _, source_x, source_y = source
        _, target_x, target_y = target
        x1 = source_x + node_width
        y1 = source_y + node_height / 2
        x2 = target_x
        y2 = target_y + node_height / 2
        mid = max(32, (x2 - x1) / 2)
        color = evidence_map_edge_color(edge.status)
        edge_markup.append(
            f'<path d="M {x1} {y1} C {x1 + mid} {y1}, {x2 - mid} {y2}, {x2} {y2}" fill="none" stroke="{color}" stroke-width="2" opacity="0.78"/>'
        )

    node_markup = []
    for node, x, y in positioned:
        node_markup.append(
            f'<g>'
            f'<rect x="{x}" y="{y}" width="{node_width}" height="{node_height}" rx="8" fill="{evidence_map_node_fill(node.node_type)}" stroke="{evidence_map_edge_color(node.status)}" stroke-width="1"/>'
            f'<text x="{x + 10}" y="{y + 21}" fill="#0f172a" font-size="12" font-weight="700">{xml_text(short_text(node.title, 20))}</text>'
            f'<text x="{x + 10}" y="{y + 40}" fill="#64748b" font-size="11">{xml_text(short_text(node.subtitle or node.status, 22))}</text>'
            f'</g>'
        )

    summary = evidence_map.summary
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="{width}" height="{height}" fill="#ffffff"/>
  <text x="24" y="{height - 18}" fill="#64748b" font-size="11">Nodes {summary["node_count"]} · Edges {summary["edge_count"]} · Coverage {summary["citation_coverage_percent"]}% · Direct {summary["direct_support_percent"]}%</text>
  {lane_markup}
  {''.join(edge_markup)}
  {''.join(node_markup)}
</svg>"""


def evidence_map_node_fill(node_type: str) -> str:
    return {
        "section": "#f8fafc",
        "claim": "#ffffff",
        "evidence": "#eff6ff",
        "source": "#ecfdf5",
        "gap": "#fffbeb",
    }.get(node_type, "#ffffff")


def evidence_map_edge_color(status: str) -> str:
    return {
        "direct_support": "#10b981",
        "weak_support": "#f59e0b",
        "missing_evidence": "#ef4444",
        "source_unavailable": "#e11d48",
        "untraced": "#94a3b8",
        "ready": "#10b981",
        "needs_evidence": "#f59e0b",
        "failed": "#ef4444",
    }.get(status, "#cbd5e1")


def build_docx_report(*, task: ResearchTask, draft: ReportDraft, created_at: str) -> bytes:
    files = {
        "[Content_Types].xml": docx_content_types_xml(),
        "_rels/.rels": docx_package_relationships_xml(),
        "docProps/core.xml": docx_core_properties_xml(task=task, draft=draft, created_at=created_at),
        "docProps/app.xml": docx_app_properties_xml(),
        "word/document.xml": docx_document_xml(task=task, draft=draft),
        "word/_rels/document.xml.rels": docx_document_relationships_xml(),
        "word/styles.xml": docx_styles_xml(),
    }
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def build_pdf_report(*, task: ResearchTask, draft: ReportDraft, created_at: str) -> bytes:
    lines = export_text_lines(task=task, draft=draft, created_at=created_at)
    wrapped_lines = [line for item in lines for line in wrap_export_line(item, PDF_LINE_CHAR_LIMIT)]
    pages = chunk_lines(wrapped_lines, PDF_LINES_PER_PAGE)
    if not pages:
        pages = [[""]]

    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        3: (
            b"<< /Type /FontDescriptor /FontName /STSong-Light /Flags 4 "
            b"/FontBBox [0 -200 1000 900] /ItalicAngle 0 /Ascent 880 /Descent -120 "
            b"/CapHeight 700 /StemV 80 >>"
        ),
        4: (
            b"<< /Type /Font /Subtype /CIDFontType0 /BaseFont /STSong-Light "
            b"/CIDSystemInfo << /Registry (Adobe) /Ordering (GB1) /Supplement 2 >> "
            b"/FontDescriptor 3 0 R >>"
        ),
        5: b"<< /Type /Font /Subtype /Type0 /BaseFont /STSong-Light /Encoding /UniGB-UCS2-H /DescendantFonts [4 0 R] >>",
    }
    page_object_ids: list[int] = []
    next_object_id = 6
    for page_lines in pages:
        page_object_id = next_object_id
        content_object_id = next_object_id + 1
        next_object_id += 2
        page_object_ids.append(page_object_id)
        content = pdf_page_content(page_lines)
        objects[page_object_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PDF_PAGE_WIDTH} {PDF_PAGE_HEIGHT}] "
            f"/Resources << /Font << /F1 5 0 R >> >> /Contents {content_object_id} 0 R >>"
        ).encode("ascii")
        objects[content_object_id] = b"<< /Length " + str(len(content)).encode("ascii") + b" >>\nstream\n" + content + b"\nendstream"

    kids = " ".join(f"{page_id} 0 R" for page_id in page_object_ids)
    objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_object_ids)} >>".encode("ascii")
    return write_pdf_objects(objects)


def build_pptx_report(*, task: ResearchTask, draft: ReportDraft, created_at: str) -> bytes:
    slides = build_presentation_slides(task=task, draft=draft)
    files = {
        "[Content_Types].xml": pptx_content_types_xml(len(slides)),
        "_rels/.rels": pptx_package_relationships_xml(),
        "docProps/core.xml": pptx_core_properties_xml(task=task, draft=draft, created_at=created_at),
        "docProps/app.xml": pptx_app_properties_xml(len(slides)),
        "ppt/presentation.xml": pptx_presentation_xml(len(slides)),
        "ppt/_rels/presentation.xml.rels": pptx_presentation_relationships_xml(len(slides)),
        "ppt/slideMasters/slideMaster1.xml": pptx_slide_master_xml(),
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": pptx_slide_master_relationships_xml(),
        "ppt/slideLayouts/slideLayout1.xml": pptx_slide_layout_xml(),
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": pptx_slide_layout_relationships_xml(),
        "ppt/theme/theme1.xml": pptx_theme_xml(),
    }
    for index, slide in enumerate(slides, start=1):
        files[f"ppt/slides/slide{index}.xml"] = pptx_slide_xml(slide, index=index)
        files[f"ppt/slides/_rels/slide{index}.xml.rels"] = pptx_slide_relationships_xml()

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def export_text_lines(*, task: ResearchTask, draft: ReportDraft, created_at: str) -> list[str]:
    lines = [
        draft.title,
        f"{task.industry_name} | {task.region} | {task.time_range}",
        f"导出时间：{created_at}",
        "",
    ]
    previous_was_blank = False
    for raw_line in draft.markdown.splitlines():
        line = raw_line.strip()
        if not line:
            if not previous_was_blank:
                lines.append("")
            previous_was_blank = True
            continue

        heading = markdown_heading(line)
        if heading is not None:
            _, text = heading
            cleaned = clean_markdown_inline(text)
            if cleaned != draft.title:
                lines.extend(["", cleaned])
            previous_was_blank = False
            continue

        bullet = markdown_bullet(line)
        if bullet is not None:
            lines.append(f"• {clean_markdown_inline(bullet)}")
            previous_was_blank = False
            continue

        lines.append(clean_markdown_inline(line))
        previous_was_blank = False
    return lines


def wrap_export_line(line: str, limit: int) -> list[str]:
    if not line:
        return [""]

    chunks: list[str] = []
    current = ""
    current_width = 0
    for char in line:
        char_width = display_width(char)
        if current and current_width + char_width > limit:
            chunks.append(current)
            current = char
            current_width = char_width
        else:
            current += char
            current_width += char_width
    if current:
        chunks.append(current)
    return chunks


def display_width(char: str) -> int:
    return 1 if ord(char) < 128 else 2


def chunk_lines(lines: list[str], size: int) -> list[list[str]]:
    return [lines[index : index + size] for index in range(0, len(lines), size)]


def pdf_page_content(page_lines: list[str]) -> bytes:
    commands = []
    for index, line in enumerate(page_lines):
        y = PDF_START_Y - index * PDF_LINE_HEIGHT
        commands.append(f"BT /F1 10 Tf {PDF_MARGIN_X} {y} Td <{pdf_hex_text(line)}> Tj ET")
    return "\n".join(commands).encode("ascii")


def pdf_hex_text(value: str) -> str:
    code_points = []
    for char in value:
        code_point = ord(char)
        code_points.append(f"{code_point:04X}" if code_point <= 0xFFFF else "003F")
    return "".join(code_points)


def write_pdf_objects(objects: dict[int, bytes]) -> bytes:
    buffer = BytesIO()
    buffer.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: dict[int, int] = {}
    for object_id in sorted(objects):
        offsets[object_id] = buffer.tell()
        buffer.write(f"{object_id} 0 obj\n".encode("ascii"))
        buffer.write(objects[object_id])
        buffer.write(b"\nendobj\n")

    xref_offset = buffer.tell()
    max_object_id = max(objects)
    buffer.write(f"xref\n0 {max_object_id + 1}\n".encode("ascii"))
    buffer.write(b"0000000000 65535 f \n")
    for object_id in range(1, max_object_id + 1):
        offset = offsets.get(object_id)
        if offset is None:
            buffer.write(b"0000000000 65535 f \n")
        else:
            buffer.write(f"{offset:010d} 00000 n \n".encode("ascii"))
    buffer.write(
        f"trailer\n<< /Size {max_object_id + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return buffer.getvalue()


def build_presentation_slides(*, task: ResearchTask, draft: ReportDraft) -> list[PresentationSlide]:
    sections = list(draft.sections or [])
    slides = [
        PresentationSlide(
            title=draft.title,
            subtitle=f"{task.industry_name} | {task.region} | {task.time_range}",
            bullets=[
                compact_pptx_text(task.research_goal or "围绕既定研究目标输出可追溯行业研究报告。"),
                f"报告版本 v{draft.version}，当前状态：{draft.status.value}",
                f"覆盖 {len(sections)} 个章节、{len(draft.evidence_ids or [])} 条证据、{len(draft.chart_suggestions or [])} 个图表建议。",
            ],
        )
    ]

    overview_bullets = [
        compact_pptx_text(task.research_goal or "研究目标暂未填写。"),
        compact_pptx_text(f"目标读者：{task.target_audience or '未指定'}"),
        compact_pptx_text(f"排除范围：{task.exclusion_scope or '未指定'}"),
    ]
    overview_bullets.extend(coverage_bullets(draft.coverage))
    slides.append(PresentationSlide(title="研究目标与覆盖", bullets=limit_pptx_bullets(overview_bullets)))

    for section in sections[:PPTX_MAX_SECTION_SLIDES]:
        if not isinstance(section, dict):
            continue
        title = compact_pptx_text(str(section.get("title") or "未命名章节"), limit=72)
        bullets = section_bullets(section)
        slides.append(PresentationSlide(title=title, bullets=limit_pptx_bullets(bullets)))

    chart_bullets = chart_suggestion_bullets(draft.chart_suggestions or [])
    if chart_bullets:
        slides.append(PresentationSlide(title="图表建议", bullets=limit_pptx_bullets(chart_bullets)))

    slides.append(
        PresentationSlide(
            title="交付与追溯",
            bullets=[
                "ZIP 包包含 report.pptx 与同源 report.md。",
                "manifest.json 记录导出选项、质量门禁和交付物清单。",
                "按导出选项保留引用、质量复核、人工复核、证据与来源快照。",
            ],
        )
    )
    return slides


def coverage_bullets(coverage: object) -> list[str]:
    if not isinstance(coverage, dict):
        return []

    bullets = []
    for key, value in coverage.items():
        if len(bullets) >= 2:
            break
        if isinstance(value, (str, int, float, bool)):
            bullets.append(compact_pptx_text(f"{key}: {value}"))
    return bullets


def section_bullets(section: dict) -> list[str]:
    bullets: list[str] = []
    summary = section.get("summary")
    if isinstance(summary, str) and summary.strip():
        bullets.append(compact_pptx_text(summary))

    claims = section.get("claims")
    if isinstance(claims, list):
        for claim in claims[:4]:
            if not isinstance(claim, dict):
                continue
            claim_text = claim.get("claim_text")
            if isinstance(claim_text, str) and claim_text.strip():
                bullets.append(compact_pptx_text(claim_text))

    missing_evidence_note = section.get("missing_evidence_note")
    if isinstance(missing_evidence_note, str) and missing_evidence_note.strip():
        bullets.append(compact_pptx_text(f"待补证：{missing_evidence_note}"))

    return bullets or ["本章节暂无可汇报要点。"]


def chart_suggestion_bullets(chart_suggestions: list[dict]) -> list[str]:
    bullets = []
    for chart in chart_suggestions[:PPTX_MAX_BULLETS_PER_SLIDE]:
        if not isinstance(chart, dict):
            continue
        title = chart.get("title") or "未命名图表"
        chart_type = chart.get("chart_type") or "chart"
        description = chart.get("description") or ""
        interpretation = chart.get("interpretation") if isinstance(chart.get("interpretation"), dict) else {}
        summary = interpretation.get("summary") if isinstance(interpretation, dict) else None
        bullets.append(compact_pptx_text(f"{title}（{chart_type}）：{summary or description}"))
    return bullets


def chart_interpretation_manifest_entries(chart_suggestions: list[dict]) -> list[dict]:
    entries = []
    for chart in chart_suggestions:
        if not isinstance(chart, dict):
            continue
        interpretation = chart.get("interpretation")
        if not isinstance(interpretation, dict) or not interpretation.get("summary"):
            continue
        entries.append(
            {
                "chart_id": chart.get("chart_id"),
                "title": chart.get("title"),
                "chart_type": chart.get("chart_type"),
                "summary": interpretation.get("summary"),
                "key_observation_count": len(interpretation.get("key_observations") or []),
                "review_note_count": len(interpretation.get("review_notes") or []),
                "edit_revision": chart.get("edit_revision", 0),
                "last_edited_at": chart.get("last_edited_at"),
                "last_edited_by": chart.get("last_edited_by"),
                "generator_version": interpretation.get("generator_version"),
            }
        )
    return entries


def limit_pptx_bullets(bullets: list[str]) -> list[str]:
    normalized = [compact_pptx_text(bullet) for bullet in bullets if bullet]
    return normalized[:PPTX_MAX_BULLETS_PER_SLIDE] or ["暂无可汇报要点。"]


def compact_pptx_text(value: str, *, limit: int = PPTX_BULLET_CHAR_LIMIT) -> str:
    text = clean_markdown_inline(str(value))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1]}…"


def pptx_content_types_xml(slide_count: int) -> str:
    slide_overrides = "\n".join(
        f'  <Override PartName="/ppt/slides/slide{index}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for index in range(1, slide_count + 1)
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
  <Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
  <Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
{slide_overrides}
</Types>"""


def pptx_package_relationships_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>"""


def pptx_core_properties_xml(*, task: ResearchTask, draft: ReportDraft, created_at: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>{xml_text(draft.title)}</dc:title>
  <dc:subject>{xml_text(task.industry_name)}</dc:subject>
  <dc:creator>{xml_text(draft.created_by)}</dc:creator>
  <cp:keywords>行业研究;发布汇报;可追溯导出</cp:keywords>
  <dcterms:created xsi:type="dcterms:W3CDTF">{xml_text(created_at)}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">{xml_text(created_at)}</dcterms:modified>
</cp:coreProperties>"""


def pptx_app_properties_xml(slide_count: int) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Industry Research Assistant</Application>
  <PresentationFormat>On-screen Show (16:9)</PresentationFormat>
  <Slides>{slide_count}</Slides>
  <ScaleCrop>false</ScaleCrop>
</Properties>"""


def pptx_presentation_xml(slide_count: int) -> str:
    slide_ids = "\n".join(
        f'    <p:sldId id="{255 + index}" r:id="rId{index + 2}"/>' for index in range(1, slide_count + 1)
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:sldMasterIdLst>
    <p:sldMasterId id="2147483648" r:id="rId1"/>
  </p:sldMasterIdLst>
  <p:sldIdLst>
{slide_ids}
  </p:sldIdLst>
  <p:sldSz cx="{PPTX_SLIDE_WIDTH}" cy="{PPTX_SLIDE_HEIGHT}" type="wide"/>
  <p:notesSz cx="6858000" cy="9144000"/>
  <p:defaultTextStyle>
    <a:defPPr><a:defRPr lang="zh-CN"/></a:defPPr>
  </p:defaultTextStyle>
</p:presentation>"""


def pptx_presentation_relationships_xml(slide_count: int) -> str:
    slide_relationships = "\n".join(
        f'  <Relationship Id="rId{index + 2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{index}.xml"/>'
        for index in range(1, slide_count + 1)
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>
{slide_relationships}
</Relationships>"""


def pptx_slide_master_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst>
    <p:sldLayoutId id="2147483649" r:id="rId1"/>
  </p:sldLayoutIdLst>
  <p:txStyles>
    <p:titleStyle><a:lvl1pPr algn="l"><a:defRPr sz="3600" b="1"/></a:lvl1pPr></p:titleStyle>
    <p:bodyStyle><a:lvl1pPr marL="285750" indent="-171450"><a:defRPr sz="1800"/></a:lvl1pPr></p:bodyStyle>
    <p:otherStyle><a:lvl1pPr><a:defRPr sz="1800"/></a:lvl1pPr></p:otherStyle>
  </p:txStyles>
</p:sldMaster>"""


def pptx_slide_master_relationships_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
</Relationships>"""


def pptx_slide_layout_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">
  <p:cSld name="Blank">
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>"""


def pptx_slide_layout_relationships_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>"""


def pptx_theme_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Industry Research">
  <a:themeElements>
    <a:clrScheme name="Industry Research">
      <a:dk1><a:srgbClr val="0F172A"/></a:dk1>
      <a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>
      <a:dk2><a:srgbClr val="334155"/></a:dk2>
      <a:lt2><a:srgbClr val="F8FAFC"/></a:lt2>
      <a:accent1><a:srgbClr val="2563EB"/></a:accent1>
      <a:accent2><a:srgbClr val="059669"/></a:accent2>
      <a:accent3><a:srgbClr val="D97706"/></a:accent3>
      <a:accent4><a:srgbClr val="7C3AED"/></a:accent4>
      <a:accent5><a:srgbClr val="0891B2"/></a:accent5>
      <a:accent6><a:srgbClr val="DB2777"/></a:accent6>
      <a:hlink><a:srgbClr val="2563EB"/></a:hlink>
      <a:folHlink><a:srgbClr val="64748B"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="Industry Research">
      <a:majorFont><a:latin typeface="Microsoft YaHei"/><a:ea typeface="Microsoft YaHei"/><a:cs typeface="Microsoft YaHei"/></a:majorFont>
      <a:minorFont><a:latin typeface="Microsoft YaHei"/><a:ea typeface="Microsoft YaHei"/><a:cs typeface="Microsoft YaHei"/></a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="Industry Research">
      <a:fillStyleLst>
        <a:solidFill><a:schemeClr val="lt1"/></a:solidFill>
        <a:solidFill><a:schemeClr val="accent1"/></a:solidFill>
        <a:solidFill><a:schemeClr val="accent2"/></a:solidFill>
      </a:fillStyleLst>
      <a:lnStyleLst>
        <a:ln w="6350" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="accent1"/></a:solidFill><a:prstDash val="solid"/></a:ln>
        <a:ln w="12700" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="accent2"/></a:solidFill><a:prstDash val="solid"/></a:ln>
        <a:ln w="19050" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="dk2"/></a:solidFill><a:prstDash val="solid"/></a:ln>
      </a:lnStyleLst>
      <a:effectStyleLst>
        <a:effectStyle><a:effectLst/></a:effectStyle>
        <a:effectStyle><a:effectLst/></a:effectStyle>
        <a:effectStyle><a:effectLst/></a:effectStyle>
      </a:effectStyleLst>
      <a:bgFillStyleLst>
        <a:solidFill><a:schemeClr val="lt1"/></a:solidFill>
        <a:solidFill><a:schemeClr val="lt2"/></a:solidFill>
        <a:solidFill><a:schemeClr val="accent1"/></a:solidFill>
      </a:bgFillStyleLst>
    </a:fmtScheme>
  </a:themeElements>
  <a:objectDefaults/>
  <a:extraClrSchemeLst/>
</a:theme>"""


def pptx_slide_xml(slide: PresentationSlide, *, index: int) -> str:
    title_shape = pptx_text_shape(
        shape_id=2,
        name="Title",
        x=609600,
        y=457200,
        cx=10972800,
        cy=914400,
        paragraphs=[slide.title],
        font_size=3200 if index == 1 else 2800,
        bold=True,
        color="0F172A",
    )
    subtitle_shape = ""
    bullet_y = 1828800
    if slide.subtitle:
        subtitle_shape = pptx_text_shape(
            shape_id=3,
            name="Subtitle",
            x=609600,
            y=1219200,
            cx=10972800,
            cy=457200,
            paragraphs=[slide.subtitle],
            font_size=1600,
            color="475569",
        )
        bullet_y = 2011680

    bullet_shape_id = 4 if slide.subtitle else 3
    bullet_shape = pptx_text_shape(
        shape_id=bullet_shape_id,
        name="Bullets",
        x=914400,
        y=bullet_y,
        cx=10363200,
        cy=4114800,
        paragraphs=slide.bullets,
        font_size=1800,
        bullet=True,
        color="334155",
    )
    footer_shape = pptx_text_shape(
        shape_id=bullet_shape_id + 1,
        name="Footer",
        x=9144000,
        y=6400800,
        cx=2438400,
        cy=274320,
        paragraphs=[f"{index}"],
        font_size=1000,
        color="94A3B8",
    )
    accent = pptx_rect_shape(shape_id=bullet_shape_id + 2, name="Accent", x=0, y=0, cx=12192000, cy=91440, color="2563EB")
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:bg><p:bgPr><a:solidFill><a:srgbClr val="F8FAFC"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
      {accent}
      {title_shape}
      {subtitle_shape}
      {bullet_shape}
      {footer_shape}
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>"""


def pptx_slide_relationships_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
</Relationships>"""


def pptx_rect_shape(*, shape_id: int, name: str, x: int, y: int, cx: int, cy: int, color: str) -> str:
    return f"""<p:sp>
        <p:nvSpPr><p:cNvPr id="{shape_id}" name="{xml_text(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
          <a:solidFill><a:srgbClr val="{color}"/></a:solidFill>
          <a:ln><a:noFill/></a:ln>
        </p:spPr>
      </p:sp>"""


def pptx_text_shape(
    *,
    shape_id: int,
    name: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
    paragraphs: list[str],
    font_size: int,
    color: str,
    bold: bool = False,
    bullet: bool = False,
) -> str:
    body = "".join(pptx_paragraph(text=text, font_size=font_size, color=color, bold=bold, bullet=bullet) for text in paragraphs)
    return f"""<p:sp>
        <p:nvSpPr><p:cNvPr id="{shape_id}" name="{xml_text(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
          <a:noFill/>
          <a:ln><a:noFill/></a:ln>
        </p:spPr>
        <p:txBody>
          <a:bodyPr wrap="square" anchor="t"/>
          <a:lstStyle/>
          {body}
        </p:txBody>
      </p:sp>"""


def pptx_paragraph(*, text: str, font_size: int, color: str, bold: bool = False, bullet: bool = False) -> str:
    bold_attr = ' b="1"' if bold else ""
    paragraph_properties = ""
    if bullet:
        paragraph_properties = '<a:pPr marL="342900" indent="-171450"><a:buChar char="•"/></a:pPr>'
    return f"""<a:p>
            {paragraph_properties}
            <a:r>
              <a:rPr lang="zh-CN" sz="{font_size}"{bold_attr}>
                <a:solidFill><a:srgbClr val="{color}"/></a:solidFill>
                <a:latin typeface="Microsoft YaHei"/>
                <a:ea typeface="Microsoft YaHei"/>
              </a:rPr>
              <a:t>{xml_text(text)}</a:t>
            </a:r>
            <a:endParaRPr lang="zh-CN" sz="{font_size}"/>
          </a:p>"""


def docx_content_types_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>"""


def docx_package_relationships_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>"""


def docx_document_relationships_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""


def docx_core_properties_xml(*, task: ResearchTask, draft: ReportDraft, created_at: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>{xml_text(draft.title)}</dc:title>
  <dc:subject>{xml_text(task.industry_name)}</dc:subject>
  <dc:creator>{xml_text(draft.created_by)}</dc:creator>
  <cp:keywords>行业研究;资料证据;质量门禁</cp:keywords>
  <dcterms:created xsi:type="dcterms:W3CDTF">{xml_text(created_at)}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">{xml_text(created_at)}</dcterms:modified>
</cp:coreProperties>"""


def docx_app_properties_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Industry Research Assistant</Application>
</Properties>"""


def docx_styles_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:after="160" w:line="360" w:lineRule="auto"/></w:pPr>
    <w:rPr><w:rFonts w:ascii="Microsoft YaHei" w:eastAsia="Microsoft YaHei" w:hAnsi="Microsoft YaHei"/><w:sz w:val="22"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Title">
    <w:name w:val="Title"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:jc w:val="center"/><w:spacing w:after="360"/></w:pPr>
    <w:rPr><w:b/><w:rFonts w:ascii="Microsoft YaHei" w:eastAsia="Microsoft YaHei" w:hAnsi="Microsoft YaHei"/><w:sz w:val="36"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:before="280" w:after="160"/><w:outlineLvl w:val="0"/></w:pPr>
    <w:rPr><w:b/><w:sz w:val="30"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:before="220" w:after="120"/><w:outlineLvl w:val="1"/></w:pPr>
    <w:rPr><w:b/><w:sz w:val="26"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading3">
    <w:name w:val="heading 3"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:before="180" w:after="100"/><w:outlineLvl w:val="2"/></w:pPr>
    <w:rPr><w:b/><w:sz w:val="24"/></w:rPr>
  </w:style>
</w:styles>"""


def docx_document_xml(*, task: ResearchTask, draft: ReportDraft) -> str:
    paragraphs = [
        docx_paragraph(draft.title, "Title"),
        docx_paragraph(f"{task.industry_name} | {task.region} | {task.time_range}", "Normal"),
    ]
    paragraphs.extend(markdown_to_docx_paragraphs(draft.markdown, title=draft.title))
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    {''.join(paragraphs)}
    <w:sectPr>
      <w:pgSz w:w="11906" w:h="16838"/>
      <w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>
    </w:sectPr>
  </w:body>
</w:document>"""


def markdown_to_docx_paragraphs(markdown: str, *, title: str) -> list[str]:
    paragraphs: list[str] = []
    previous_was_blank = False
    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line:
            previous_was_blank = True
            continue
        heading = markdown_heading(line)
        if heading is not None:
            level, text = heading
            if text == title:
                continue
            paragraphs.append(docx_paragraph(clean_markdown_inline(text), f"Heading{min(level, 3)}"))
            previous_was_blank = False
            continue
        bullet = markdown_bullet(line)
        if bullet is not None:
            paragraphs.append(docx_paragraph(f"• {clean_markdown_inline(bullet)}", "Normal"))
            previous_was_blank = False
            continue
        if previous_was_blank and paragraphs:
            paragraphs.append(docx_paragraph("", "Normal"))
        paragraphs.append(docx_paragraph(clean_markdown_inline(line), "Normal"))
        previous_was_blank = False
    return paragraphs


def markdown_heading(line: str) -> tuple[int, str] | None:
    match = re.match(r"^(#{1,6})\s+(.+)$", line)
    if match is None:
        return None
    return len(match.group(1)), match.group(2).strip()


def markdown_bullet(line: str) -> str | None:
    match = re.match(r"^[-*]\s+(.+)$", line)
    return match.group(1).strip() if match else None


def clean_markdown_inline(value: str) -> str:
    value = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1（\2）", value)
    return value.replace("**", "").replace("__", "").replace("`", "").strip()


def docx_paragraph(text: str, style_id: str) -> str:
    return f"""<w:p>
      <w:pPr><w:pStyle w:val="{style_id}"/></w:pPr>
      <w:r><w:t xml:space="preserve">{xml_text(text)}</w:t></w:r>
    </w:p>"""


def xml_text(value: object) -> str:
    return xml_escape(str(value), {'"': "&quot;", "'": "&apos;"})


def task_snapshot(task: ResearchTask) -> dict:
    return {
        "task_id": str(task.task_id),
        "industry_name": task.industry_name,
        "region": task.region,
        "time_range": task.time_range,
        "research_goal": task.research_goal,
        "target_audience": task.target_audience,
        "exclusion_scope": task.exclusion_scope,
        "report_template": task.report_template.value,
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


def evidence_map_snapshot(evidence_map: EvidenceMapResult) -> dict:
    return {
        "task_id": str(evidence_map.task_id),
        "draft_id": str(evidence_map.draft_id),
        "draft_version": evidence_map.draft_version,
        "report_template": evidence_map.report_template,
        "template_name": evidence_map.template_name,
        "summary": evidence_map.summary,
        "nodes": [
            {
                "node_id": node.node_id,
                "node_type": node.node_type,
                "entity_id": node.entity_id,
                "label": node.label,
                "title": node.title,
                "subtitle": node.subtitle,
                "status": node.status,
                "score": node.score,
                "group": node.group,
                "metadata": node.metadata,
            }
            for node in evidence_map.nodes
        ],
        "edges": [
            {
                "edge_id": edge.edge_id,
                "source_node_id": edge.source_node_id,
                "target_node_id": edge.target_node_id,
                "edge_type": edge.edge_type,
                "status": edge.status,
                "label": edge.label,
                "score": edge.score,
                "metadata": edge.metadata,
            }
            for edge in evidence_map.edges
        ],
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
        "include_evidence_map": options.include_evidence_map,
        "include_knowledge_graph": options.include_knowledge_graph,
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


def short_text(value: str, limit: int) -> str:
    return value if len(value) <= limit else f"{value[:limit]}..."


def iso_or_none(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
