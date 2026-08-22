from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.operation_log import OperationLog
from app.models.source_discovery import SourceDiscoveryCandidate, SourceDiscoveryRun
from app.models.workspace_artifact import WorkspaceArtifact
from app.services import source_discovery_service, source_ingestion_service
from app.services.source_ingestion_service import FetchedDocument
from tests.api.test_sources import create_confirmed_task, get_test_db

client = TestClient(app)


def fake_bocha_response() -> dict:
    return {
        "webPages": {
            "value": [
                {
                    "name": "Charging Infrastructure Market Report",
                    "url": "https://www.stats.gov.cn/report.html",
                    "siteName": "National Bureau of Statistics",
                    "snippet": "Charging infrastructure grew in 2024.",
                    "summary": "A public report about charging infrastructure.",
                    "datePublished": "2025-01-05T00:00:00Z",
                },
                {
                    "name": "Login Required Report",
                    "url": "https://example.com/login?next=report",
                    "siteName": "Example",
                    "snippet": "Login page.",
                },
            ]
        }
    }


def test_discover_sources_with_bocha_persists_run_candidates_artifact_and_log(session, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service, "bocha_web_search", lambda **_: fake_bocha_response())

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/discover",
        json={"query": "charging infrastructure market", "count": 2, "created_by": "user-1"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["task_id"] == str(task.task_id)
    assert body["run"]["provider"] == "bocha"
    assert body["run"]["status"] == "completed"
    assert body["run"]["returned_count"] == 2
    assert len(body["candidates"]) == 2
    assert body["candidates"][0]["status"] == "candidate"
    assert body["candidates"][0]["source_tier_hint"] == "tier_1"
    assert body["candidates"][1]["status"] == "blocked"
    assert body["candidates"][1]["import_error"]

    stored_run = session.scalars(select(SourceDiscoveryRun).where(SourceDiscoveryRun.task_id == task.task_id)).one()
    assert str(stored_run.run_id) == body["run"]["run_id"]
    assert len(session.scalars(select(SourceDiscoveryCandidate).where(SourceDiscoveryCandidate.run_id == stored_run.run_id)).all()) == 2

    artifact = session.scalars(
        select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "source_discovery_snapshot")
    ).one()
    assert artifact.artifact_metadata["run_id"] == body["run"]["run_id"]
    log = session.scalars(select(OperationLog).where(OperationLog.task_id == task.task_id, OperationLog.action == "source_discovery_completed")).one()
    assert log.details["candidate_count"] == 2
    app.dependency_overrides.clear()


def test_import_discovered_source_reuses_url_ingestion_and_updates_candidate(session, monkeypatch, tmp_path):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service, "bocha_web_search", lambda **_: fake_bocha_response())

    def fake_fetch_url(url: str) -> FetchedDocument:
        return FetchedDocument(
            final_url=url,
            content=b"<html><body><h1>Market report</h1><p>Charging pile count grew.</p></body></html>",
            content_type="text/html; charset=utf-8",
            status_code=200,
        )

    monkeypatch.setattr(source_ingestion_service, "fetch_url", fake_fetch_url)
    monkeypatch.setattr(source_ingestion_service, "resolve_storage_root", lambda: tmp_path)

    discovered = client.post(f"/api/v1/research-tasks/{task.task_id}/sources/discover", json={"query": "charging", "count": 2}).json()
    candidate_id = discovered["candidates"][0]["candidate_id"]
    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/import-discovered",
        json={"candidates": [{"candidate_id": candidate_id}], "created_by": "user-1"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["imported_count"] == 1
    assert body["failed_count"] == 0
    assert body["results"][0]["source"]["status"] == "ready"
    assert body["candidates"][0]["status"] == "imported"
    assert UUID(body["candidates"][0]["source_id"])

    candidate = session.get(SourceDiscoveryCandidate, UUID(candidate_id))
    assert candidate.source_id is not None
    assert candidate.status.value == "imported"
    app.dependency_overrides.clear()


def test_importing_already_imported_candidate_counts_duplicate_without_overwriting_status(session, monkeypatch, tmp_path):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service, "bocha_web_search", lambda **_: fake_bocha_response())

    def fake_fetch_url(url: str) -> FetchedDocument:
        return FetchedDocument(
            final_url=url,
            content=b"<html><body><h1>Market report</h1><p>Charging pile count grew.</p></body></html>",
            content_type="text/html; charset=utf-8",
            status_code=200,
        )

    monkeypatch.setattr(source_ingestion_service, "fetch_url", fake_fetch_url)
    monkeypatch.setattr(source_ingestion_service, "resolve_storage_root", lambda: tmp_path)

    discovered = client.post(f"/api/v1/research-tasks/{task.task_id}/sources/discover", json={"query": "charging", "count": 2}).json()
    candidate_id = discovered["candidates"][0]["candidate_id"]
    first_import = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/import-discovered",
        json={"candidates": [{"candidate_id": candidate_id}], "created_by": "user-1"},
    )
    second_import = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/import-discovered",
        json={"candidates": [{"candidate_id": candidate_id}], "created_by": "user-1"},
    )

    assert first_import.status_code == 201
    assert second_import.status_code == 201
    body = second_import.json()
    assert body["imported_count"] == 0
    assert body["duplicate_count"] == 1
    assert body["candidates"][0]["status"] == "imported"
    assert body["candidates"][0]["import_error"] == "该候选来源已导入。"
    app.dependency_overrides.clear()


def test_rediscovering_imported_candidate_keeps_imported_status(session, monkeypatch, tmp_path):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service, "bocha_web_search", lambda **_: fake_bocha_response())

    def fake_fetch_url(url: str) -> FetchedDocument:
        return FetchedDocument(
            final_url=url,
            content=b"<html><body><h1>Market report</h1><p>Charging pile count grew.</p></body></html>",
            content_type="text/html; charset=utf-8",
            status_code=200,
        )

    monkeypatch.setattr(source_ingestion_service, "fetch_url", fake_fetch_url)
    monkeypatch.setattr(source_ingestion_service, "resolve_storage_root", lambda: tmp_path)

    discovered = client.post(f"/api/v1/research-tasks/{task.task_id}/sources/discover", json={"query": "charging", "count": 2}).json()
    candidate_id = discovered["candidates"][0]["candidate_id"]
    imported = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/import-discovered",
        json={"candidates": [{"candidate_id": candidate_id}], "created_by": "user-1"},
    )
    rediscovered = client.post(f"/api/v1/research-tasks/{task.task_id}/sources/discover", json={"query": "charging", "count": 2})

    assert imported.status_code == 201
    assert rediscovered.status_code == 201
    rediscovered_candidate = next(candidate for candidate in rediscovered.json()["candidates"] if candidate["candidate_id"] == candidate_id)
    assert rediscovered_candidate["status"] == "imported"
    assert rediscovered_candidate["source_id"] == imported.json()["candidates"][0]["source_id"]
    app.dependency_overrides.clear()


def test_import_discovered_source_skips_blocked_candidate(session, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service, "bocha_web_search", lambda **_: fake_bocha_response())
    discovered = client.post(f"/api/v1/research-tasks/{task.task_id}/sources/discover", json={"query": "charging", "count": 2}).json()
    blocked_id = next(candidate["candidate_id"] for candidate in discovered["candidates"] if candidate["status"] == "blocked")

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/import-discovered",
        json={"candidates": [{"candidate_id": blocked_id}], "created_by": "user-1"},
    )

    assert response.status_code == 201
    assert response.json()["failed_count"] == 1
    assert response.json()["results"] == []
    app.dependency_overrides.clear()


def test_discover_sources_records_failed_run_when_bocha_call_fails(session, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)

    def fail_bocha_search(**_):
        raise source_discovery_service.SourceDiscoveryError("博查搜索请求失败，请稍后重试。", status_code=502)

    monkeypatch.setattr(source_discovery_service, "bocha_web_search", fail_bocha_search)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/discover",
        json={"query": "charging infrastructure", "count": 2, "created_by": "user-1"},
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "博查搜索请求失败，请稍后重试。"
    stored_run = session.scalars(select(SourceDiscoveryRun).where(SourceDiscoveryRun.task_id == task.task_id)).one()
    assert stored_run.status.value == "failed"
    assert stored_run.failed_count == 1
    assert stored_run.raw_response["error"] == "博查搜索请求失败，请稍后重试。"
    log = session.scalars(select(OperationLog).where(OperationLog.task_id == task.task_id, OperationLog.action == "source_discovery_failed")).one()
    assert log.details["run_id"] == str(stored_run.run_id)
    app.dependency_overrides.clear()


def test_discover_sources_requires_bocha_api_key(session, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service.settings, "bocha_api_key", "")

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/discover",
        json={"query": "charging infrastructure", "count": 2},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "缺少博查 API Key，请配置 BOCHA_API_KEY 后重试。"
    app.dependency_overrides.clear()
