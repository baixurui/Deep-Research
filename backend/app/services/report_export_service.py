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
from app.services.source_ingestion_service import resolve_storage_root

EXPORT_GENERATOR_VERSION = "traceable_version_export_v2"
SUPPORTED_EXPORT_FORMATS = {ExportFormat.MARKDOWN_ZIP, ExportFormat.DOCX_ZIP}
ExportFileContent = str | bytes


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


def write_zip_package(path: Path, files: dict[str, ExportFileContent]) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def included_artifact_entries(files: dict[str, ExportFileContent]) -> list[dict]:
    return [{"path": name, "kind": artifact_kind_for_file(name), "size_bytes": export_file_size(content)} for name, content in files.items()]


def export_file_size(content: ExportFileContent) -> int:
    return len(content) if isinstance(content, bytes) else len(content.encode("utf-8"))


def artifact_kind_for_file(name: str) -> str:
    return {
        "report.md": "report_markdown",
        "report.docx": "report_docx",
        "manifest.json": "export_manifest",
        "draft.json": "draft_snapshot",
        "task.json": "task_snapshot",
        "citations.json": "citation_trace_snapshot",
        "quality-review.json": "quality_review_snapshot",
        "human-review.json": "human_review_snapshot",
        "evidence.json": "evidence_snapshot",
        "sources.json": "source_snapshot",
    }.get(name, "export_file")


def deliverables_for_export_format(export_format: ExportFormat) -> list[dict]:
    if export_format == ExportFormat.DOCX_ZIP:
        return [
            {"path": "report.docx", "kind": "report_docx", "description": "可直接打开的 DOCX 发布稿。"},
            {"path": "report.md", "kind": "report_markdown", "description": "与 DOCX 同源的 Markdown 正文。"},
        ]
    return [{"path": "report.md", "kind": "report_markdown", "description": "Markdown 报告正文。"}]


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
