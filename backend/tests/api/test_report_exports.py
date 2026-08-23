from __future__ import annotations

import json
import zipfile
from io import BytesIO
from pathlib import Path
from uuid import UUID
from xml.etree import ElementTree

from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import select

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.export_record import ExportRecord
from app.models.human_review import HumanReview
from app.models.operation_log import OperationLog
from app.models.review_record import ReviewRecord
from app.models.workspace_artifact import WorkspaceArtifact
from tests.api.test_citation_traces import create_task_workspace_and_draft, get_test_db
from tests.api.test_quality_reviews import create_passing_task_workspace_and_draft

client = TestClient(app)


def test_report_export_creates_traceable_zip_record_artifact_log_and_download(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    export_path: Path | None = None
    try:
        task, draft = create_passing_task_workspace_and_draft(session)
        quality_response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run",
            json={"created_by": "critic-1"},
        )
        quality_review = session.get(ReviewRecord, UUID(quality_response.json()["review"]["review_id"]))
        assert quality_review is not None
        human_review = HumanReview(
            workspace=task.workspace,
            task=task,
            source_draft=draft,
            result_draft=draft,
            quality_review=quality_review,
            status="applied",
            revision_mode="manual_edit",
            reviewer_id="reviewer-1",
            section_id="summary",
            instruction="确认当前版本可进入正式导出。",
            original_section_snapshot=draft.sections[0],
            revised_section_snapshot=draft.sections[0],
            required_actions_snapshot=[],
            change_summary="确认当前版本可导出。",
            created_by="reviewer-1",
        )
        session.add(human_review)
        session.commit()

        response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports",
            json={"created_by": "exporter-1"},
        )

        assert response.status_code == 201
        body = response.json()
        assert body["created"] is True
        export = body["export"]
        assert export["status"] == "ready"
        assert export["export_format"] == "markdown_zip"
        assert export["quality_review_id"] == str(quality_review.review_id)
        assert export["human_review_id"] == str(human_review.revision_id)
        assert export["package_size_bytes"] > 0
        assert len(export["package_checksum"]) == 64
        assert export["download_url"].endswith(f"/exports/{export['export_id']}/download")
        assert export["manifest"]["formal_export"] is True
        assert export["manifest"]["quality_gate"]["passed"] is True
        assert export["manifest"]["provenance_counts"]["citation_count"] == 2
        assert export["manifest"]["provenance_counts"]["evidence_count"] == 2
        assert export["manifest"]["provenance_counts"]["source_count"] == 1

        export_path = Path(export["package_path"])
        assert export_path.exists()
        with zipfile.ZipFile(export_path) as archive:
            names = set(archive.namelist())
            assert {
                "report.md",
                "manifest.json",
                "task.json",
                "draft.json",
                "citations.json",
                "quality-review.json",
                "human-review.json",
                "evidence.json",
                "sources.json",
                "evidence-map.json",
                "evidence-map.svg",
                "knowledge-graph.json",
                "knowledge-graph.svg",
            }.issubset(names)
            manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
            assert manifest["export_id"] == export["export_id"]
            assert manifest["draft"]["version"] == draft.version
            assert manifest["evidence_map"]["included"] is True
            assert manifest["provenance_counts"]["evidence_map_node_count"] > 0
            evidence_map = json.loads(archive.read("evidence-map.json").decode("utf-8"))
            assert evidence_map["summary"]["node_count"] == manifest["evidence_map"]["node_count"]
            assert evidence_map["nodes"]
            assert archive.read("evidence-map.svg").decode("utf-8").startswith("<svg")
            knowledge_graph = json.loads(archive.read("knowledge-graph.json").decode("utf-8"))
            assert knowledge_graph["summary"]["node_count"] == manifest["knowledge_graph"]["node_count"]
            assert knowledge_graph["summary"]["triple_count"] == manifest["knowledge_graph"]["triple_count"]
            assert knowledge_graph["nodes"]
            assert knowledge_graph["triples"]
            assert archive.read("knowledge-graph.svg").decode("utf-8").startswith("<svg")

        evidence_map_artifacts = {item["path"]: item for item in export["included_artifacts"]}
        assert evidence_map_artifacts["evidence-map.json"]["kind"] == "evidence_map_snapshot"
        assert evidence_map_artifacts["evidence-map.svg"]["kind"] == "evidence_map_svg"
        assert evidence_map_artifacts["knowledge-graph.json"]["kind"] == "knowledge_graph_snapshot"
        assert evidence_map_artifacts["knowledge-graph.svg"]["kind"] == "knowledge_graph_svg"

        stored = session.scalars(select(ExportRecord).where(ExportRecord.task_id == task.task_id)).one()
        assert str(stored.export_id) == export["export_id"]

        artifact = session.scalars(
            select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "version_export_package")
        ).one()
        assert artifact.artifact_metadata["export_id"] == export["export_id"]
        assert artifact.artifact_metadata["package_checksum"] == export["package_checksum"]

        log = session.scalars(select(OperationLog).where(OperationLog.task_id == task.task_id, OperationLog.action == "version_export_created")).one()
        assert log.details["export_id"] == export["export_id"]
        assert log.details["artifact_id"] == str(artifact.artifact_id)

        download_response = client.get(export["download_url"])
        assert download_response.status_code == 200
        assert download_response.content.startswith(b"PK")
    finally:
        if export_path and export_path.exists():
            export_path.unlink()
        app.dependency_overrides.clear()


def test_report_export_blocks_formal_export_without_passed_quality_gate(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    try:
        task, draft, _ = create_task_workspace_and_draft(session)
        no_review_response = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports", json={})
        assert no_review_response.status_code == 409
        assert no_review_response.json()["detail"] == "正式导出前需要先运行质量门禁并通过。"

        client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run", json={})
        blocked_response = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports", json={})
        assert blocked_response.status_code == 409
        assert blocked_response.json()["detail"] == "正式导出被质量门禁拦截：最新质量门禁未通过。"
    finally:
        app.dependency_overrides.clear()


def test_report_export_can_create_non_formal_package_when_gate_is_disabled(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    export_path: Path | None = None
    try:
        task, draft, _ = create_task_workspace_and_draft(session)

        response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports",
            json={"require_quality_passed": False, "include_quality_review": False, "created_by": "exporter-1"},
        )

        assert response.status_code == 201
        export = response.json()["export"]
        export_path = Path(export["package_path"])
        assert export["quality_review_id"] is None
        assert export["manifest"]["formal_export"] is False
        assert export["manifest"]["quality_gate"]["required"] is False
        assert export_path.exists()
        with zipfile.ZipFile(export_path) as archive:
            assert "quality-review.json" not in set(archive.namelist())
    finally:
        if export_path and export_path.exists():
            export_path.unlink()
        app.dependency_overrides.clear()


def test_report_export_can_exclude_evidence_map_snapshot(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    export_path: Path | None = None
    try:
        task, draft, _ = create_task_workspace_and_draft(session)

        response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports",
            json={"require_quality_passed": False, "include_evidence_map": False, "created_by": "exporter-1"},
        )

        assert response.status_code == 201
        export = response.json()["export"]
        export_path = Path(export["package_path"])
        assert export["manifest"]["evidence_map"]["included"] is False
        assert export["manifest"]["provenance_counts"]["evidence_map_node_count"] == 0
        with zipfile.ZipFile(export_path) as archive:
            names = set(archive.namelist())
            assert "evidence-map.json" not in names
            assert "evidence-map.svg" not in names
    finally:
        if export_path and export_path.exists():
            export_path.unlink()
        app.dependency_overrides.clear()


def test_report_export_can_exclude_knowledge_graph_snapshot(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    export_path: Path | None = None
    try:
        task, draft, _ = create_task_workspace_and_draft(session)

        response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports",
            json={"require_quality_passed": False, "include_knowledge_graph": False, "created_by": "exporter-1"},
        )

        assert response.status_code == 201
        export = response.json()["export"]
        export_path = Path(export["package_path"])
        assert export["manifest"]["knowledge_graph"]["included"] is False
        assert export["manifest"]["provenance_counts"]["knowledge_graph_node_count"] == 0
        assert export["manifest"]["provenance_counts"]["knowledge_graph_edge_count"] == 0
        with zipfile.ZipFile(export_path) as archive:
            names = set(archive.namelist())
            assert "knowledge-graph.json" not in names
            assert "knowledge-graph.svg" not in names
    finally:
        if export_path and export_path.exists():
            export_path.unlink()
        app.dependency_overrides.clear()


def test_report_export_can_create_docx_release_package(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    export_path: Path | None = None
    try:
        task, draft = create_passing_task_workspace_and_draft(session)
        client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run", json={})

        response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports",
            json={"export_format": "docx_zip", "created_by": "exporter-1"},
        )

        assert response.status_code == 201
        export = response.json()["export"]
        export_path = Path(export["package_path"])
        assert export["export_format"] == "docx_zip"
        assert export["manifest"]["options"]["export_format"] == "docx_zip"
        assert export["manifest"]["deliverables"][0]["path"] == "report.docx"
        docx_artifact = next(item for item in export["included_artifacts"] if item["path"] == "report.docx")
        assert docx_artifact["kind"] == "report_docx"
        assert docx_artifact["size_bytes"] > 0
        assert export_path.exists()

        with zipfile.ZipFile(export_path) as package:
            package_names = set(package.namelist())
            assert {"report.docx", "report.md", "manifest.json", "citations.json", "quality-review.json"}.issubset(package_names)
            docx_bytes = package.read("report.docx")

        with zipfile.ZipFile(BytesIO(docx_bytes)) as docx:
            docx_names = set(docx.namelist())
            assert {"[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/_rels/document.xml.rels", "word/styles.xml"}.issubset(docx_names)
            document_xml = docx.read("word/document.xml").decode("utf-8")
            assert draft.title in document_xml
            assert "# " not in document_xml
    finally:
        if export_path and export_path.exists():
            export_path.unlink()
        app.dependency_overrides.clear()


def test_report_export_can_create_pdf_release_package(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    export_path: Path | None = None
    try:
        task, draft = create_passing_task_workspace_and_draft(session)
        client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run", json={})

        response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports",
            json={"export_format": "pdf_zip", "created_by": "exporter-1"},
        )

        assert response.status_code == 201
        export = response.json()["export"]
        export_path = Path(export["package_path"])
        assert export["export_format"] == "pdf_zip"
        assert export["manifest"]["options"]["export_format"] == "pdf_zip"
        assert export["manifest"]["deliverables"][0]["path"] == "report.pdf"
        pdf_artifact = next(item for item in export["included_artifacts"] if item["path"] == "report.pdf")
        assert pdf_artifact["kind"] == "report_pdf"
        assert pdf_artifact["size_bytes"] > 0
        assert export_path.exists()

        with zipfile.ZipFile(export_path) as package:
            package_names = set(package.namelist())
            assert {"report.pdf", "report.md", "manifest.json", "citations.json", "quality-review.json"}.issubset(package_names)
            pdf_bytes = package.read("report.pdf")

        assert pdf_bytes.startswith(b"%PDF-")
        assert pdf_bytes.rstrip().endswith(b"%%EOF")
        assert len(PdfReader(BytesIO(pdf_bytes)).pages) >= 1
    finally:
        if export_path and export_path.exists():
            export_path.unlink()
        app.dependency_overrides.clear()


def test_report_export_can_create_pptx_release_package(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    export_path: Path | None = None
    try:
        task, draft = create_passing_task_workspace_and_draft(session)
        client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run", json={})

        response = client.post(
            f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports",
            json={"export_format": "pptx_zip", "created_by": "exporter-1"},
        )

        assert response.status_code == 201
        export = response.json()["export"]
        export_path = Path(export["package_path"])
        assert export["export_format"] == "pptx_zip"
        assert export["manifest"]["options"]["export_format"] == "pptx_zip"
        assert export["manifest"]["deliverables"][0]["path"] == "report.pptx"
        pptx_artifact = next(item for item in export["included_artifacts"] if item["path"] == "report.pptx")
        assert pptx_artifact["kind"] == "report_pptx"
        assert pptx_artifact["size_bytes"] > 0
        assert export_path.exists()

        with zipfile.ZipFile(export_path) as package:
            package_names = set(package.namelist())
            assert {"report.pptx", "report.md", "manifest.json", "citations.json", "quality-review.json"}.issubset(package_names)
            pptx_bytes = package.read("report.pptx")

        with zipfile.ZipFile(BytesIO(pptx_bytes)) as pptx:
            pptx_names = set(pptx.namelist())
            assert {
                "[Content_Types].xml",
                "_rels/.rels",
                "docProps/core.xml",
                "docProps/app.xml",
                "ppt/presentation.xml",
                "ppt/_rels/presentation.xml.rels",
                "ppt/slides/slide1.xml",
                "ppt/slides/_rels/slide1.xml.rels",
                "ppt/slideMasters/slideMaster1.xml",
                "ppt/slideLayouts/slideLayout1.xml",
                "ppt/theme/theme1.xml",
            }.issubset(pptx_names)
            ElementTree.fromstring(pptx.read("[Content_Types].xml").decode("utf-8"))
            slide_xml = pptx.read("ppt/slides/slide1.xml").decode("utf-8")
            ElementTree.fromstring(slide_xml)
            assert draft.title in slide_xml
    finally:
        if export_path and export_path.exists():
            export_path.unlink()
        app.dependency_overrides.clear()


def test_list_latest_and_missing_report_exports(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    export_path: Path | None = None
    try:
        task, draft = create_passing_task_workspace_and_draft(session)
        client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/quality-reviews/run", json={})
        created = client.post(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports", json={}).json()
        export_path = Path(created["export"]["package_path"])

        list_response = client.get(f"/api/v1/research-tasks/{task.task_id}/drafts/{draft.draft_id}/exports")
        latest_response = client.get(f"/api/v1/research-tasks/{task.task_id}/exports/latest")
        missing_id = UUID("550e8400-e29b-41d4-a716-446655440000")
        missing_response = client.get(f"/api/v1/research-tasks/{task.task_id}/exports/{missing_id}/download")

        assert list_response.status_code == 200
        assert latest_response.status_code == 200
        assert missing_response.status_code == 404
        assert list_response.json()[0]["export_id"] == created["export"]["export_id"]
        assert latest_response.json()["export"]["export_id"] == created["export"]["export_id"]
        assert missing_response.json()["detail"] == "未找到版本导出记录。"
    finally:
        if export_path and export_path.exists():
            export_path.unlink()
        app.dependency_overrides.clear()
