from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.dependencies import get_db
from app.main import app
from app.models.enums import ReportTemplateKey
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


def fake_mixed_quality_bocha_response() -> dict:
    return {
        "webPages": {
            "value": [
                {
                    "name": "Downloaded industry report",
                    "url": "https://max.book118.com/html/2025/0101/123456.shtm",
                    "siteName": "Book118",
                    "snippet": "New energy vehicle market report download.",
                },
                {
                    "name": "New energy vehicle policy notice",
                    "url": "https://www.miit.gov.cn/zwgk/zcwj/wjfb/2025/report.html",
                    "siteName": "Ministry of Industry and Information Technology",
                    "snippet": "New energy vehicle policy and industry management notice.",
                    "datePublished": "2025-02-01T00:00:00Z",
                },
                {
                    "name": "Automobile production and sales data",
                    "url": "https://www.caam.org.cn/chn/4/cate_39/con_5236823.html",
                    "siteName": "China Association of Automobile Manufacturers",
                    "snippet": "New energy vehicle sales and market data.",
                    "datePublished": "2025-01-20T00:00:00Z",
                },
                {
                    "name": "Self-media market opinion",
                    "url": "https://www.163.com/dy/article/example.html",
                    "siteName": "NetEase",
                    "snippet": "Opinion article about new energy vehicles.",
                },
            ]
        }
    }


def fake_low_quality_only_response() -> dict:
    return {
        "webPages": {
            "value": [
                {
                    "name": "Downloaded industry report",
                    "url": "https://max.book118.com/html/2025/0101/123456.shtm",
                    "siteName": "Book118",
                    "snippet": "New energy vehicle market report download.",
                }
            ]
        }
    }


def fake_miit_boost_response() -> dict:
    return {
        "webPages": {
            "value": [
                {
                    "name": "New energy vehicle policy notice",
                    "url": "https://www.miit.gov.cn/zwgk/zcwj/wjfb/2025/report.html",
                    "siteName": "Ministry of Industry and Information Technology",
                    "snippet": "New energy vehicle policy and industry management notice.",
                    "datePublished": "2025-02-01T00:00:00Z",
                }
            ]
        }
    }


def fake_general_web_bocha_response() -> dict:
    return {
        "webPages": {
            "value": [
                {
                    "name": "Industry market overview",
                    "url": "https://www.ocn.com.cn/report/2025/nev-market.html",
                    "siteName": "OCN",
                    "snippet": "New energy vehicle market and policy overview.",
                    "datePublished": "2025-03-01T00:00:00Z",
                }
            ]
        }
    }


def fake_policy_template_bocha_response() -> dict:
    return {
        "webPages": {
            "value": [
                {
                    "name": "新能源汽车准入政策通知",
                    "url": "https://www.miit.gov.cn/zwgk/zcwj/wjfb/2025/policy.html",
                    "siteName": "工业和信息化部",
                    "snippet": "新能源汽车政策监管、合规标准、准入要求和产业影响说明。",
                    "datePublished": "2025-04-01T00:00:00Z",
                },
                {
                    "name": "新能源汽车市场规模简报",
                    "url": "https://www.stats.gov.cn/report/nev-market.html",
                    "siteName": "国家统计局",
                    "snippet": "新能源汽车市场规模、增长趋势和产量数据。",
                    "datePublished": "2025-03-01T00:00:00Z",
                },
            ]
        }
    }


def test_get_source_discovery_suggestions_returns_template_context(session):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    task.report_template = ReportTemplateKey.POLICY_IMPACT
    session.commit()

    response = client.get(f"/api/v1/research-tasks/{task.task_id}/sources/discovery-suggestions")

    assert response.status_code == 200
    body = response.json()
    assert body["task_id"] == str(task.task_id)
    assert body["report_template"] == "policy_impact"
    assert body["template_name"] == "政策影响分析"
    assert "新能源" in body["suggested_query"]
    assert "政策监管" in body["recommended_subjects"]
    assert "合规" in body["template_terms"]
    assert "samr.gov.cn" in body["boost_domains"]
    assert any("site:samr.gov.cn" in query for query in body["boost_queries"])
    app.dependency_overrides.clear()


def test_discover_sources_uses_template_context_for_boosts_scoring_and_metadata(session, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    task.report_template = ReportTemplateKey.POLICY_IMPACT
    session.commit()
    queries: list[str] = []

    def fake_bocha_search(**kwargs):
        queries.append(kwargs["query"])
        return fake_policy_template_bocha_response()

    monkeypatch.setattr(source_discovery_service, "bocha_web_search", fake_bocha_search)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/discover",
        json={"query": "新能源汽车", "count": 2, "created_by": "user-1"},
    )

    assert response.status_code == 201
    body = response.json()
    assert any("site:samr.gov.cn" in query and "政策" in query for query in queries)
    assert body["run"]["metadata"]["report_template"] == "policy_impact"
    assert body["run"]["metadata"]["template_name"] == "政策影响分析"
    assert "政策监管" in body["run"]["metadata"]["recommended_subjects"]
    assert any("site:samr.gov.cn" in query for query in body["run"]["metadata"]["boost_queries"])

    first_candidate = body["candidates"][0]
    quality = first_candidate["metadata"]["quality"]
    assert quality["template"]["key"] == "policy_impact"
    assert quality["template_relevance_score"] > 0
    assert "政策监管" in quality["matched_template_subjects"]
    assert quality["score_breakdown"]["template_relevance"] == quality["template_relevance_score"]
    assert any("政策影响分析模板主题" in signal for signal in quality["signals"])

    artifact = session.scalars(
        select(WorkspaceArtifact).where(WorkspaceArtifact.task_id == task.task_id, WorkspaceArtifact.artifact_type == "source_discovery_snapshot")
    ).one()
    assert artifact.artifact_metadata["report_template"] == "policy_impact"
    assert "政策影响分析" == artifact.artifact_metadata["template_name"]
    app.dependency_overrides.clear()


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


def test_discover_sources_reranks_trusted_candidates_and_skips_low_quality_domains(session, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service, "bocha_web_search", lambda **_: fake_mixed_quality_bocha_response())

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/discover",
        json={"query": "new energy vehicle market policy", "count": 4, "created_by": "user-1"},
    )

    assert response.status_code == 201
    candidates = response.json()["candidates"]
    assert [candidate["normalized_url"].split("/")[2] for candidate in candidates[:2]] == ["www.miit.gov.cn", "www.caam.org.cn"]
    low_quality_candidates = {candidate["normalized_url"].split("/")[2]: candidate for candidate in candidates[2:]}
    assert set(low_quality_candidates) == {"max.book118.com", "www.163.com"}
    assert candidates[0]["source_tier_hint"] == "tier_1"
    assert candidates[0]["score"] > candidates[2]["score"]
    assert candidates[0]["metadata"]["quality"]["profile"] == "official"
    assert candidates[1]["metadata"]["quality"]["profile"] == "industry_association"
    assert low_quality_candidates["max.book118.com"]["status"] == "skipped"
    assert low_quality_candidates["max.book118.com"]["metadata"]["quality"]["profile"] == "low_quality_repository"
    assert low_quality_candidates["max.book118.com"]["import_error"]
    assert low_quality_candidates["www.163.com"]["status"] == "skipped"
    app.dependency_overrides.clear()


def test_discover_sources_runs_trusted_domain_boost_queries(session, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    queries: list[str] = []

    def fake_bocha_search(**kwargs):
        queries.append(kwargs["query"])
        if "site:miit.gov.cn" in kwargs["query"]:
            return fake_miit_boost_response()
        return fake_low_quality_only_response()

    monkeypatch.setattr(source_discovery_service, "bocha_web_search", fake_bocha_search)

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/discover",
        json={"query": "new energy vehicle market policy", "count": 4, "created_by": "user-1"},
    )

    assert response.status_code == 201
    candidates = response.json()["candidates"]
    assert candidates[0]["normalized_url"].split("/")[2] == "www.miit.gov.cn"
    assert candidates[0]["metadata"]["quality"]["profile"] == "official"
    assert any("site:miit.gov.cn" in query for query in queries)
    assert any(candidate["status"] == "skipped" for candidate in candidates)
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


def test_import_discovered_source_skips_quality_rejected_candidate(session, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service, "bocha_web_search", lambda **_: fake_mixed_quality_bocha_response())
    discovered = client.post(f"/api/v1/research-tasks/{task.task_id}/sources/discover", json={"query": "new energy vehicle market", "count": 4}).json()
    skipped_id = next(candidate["candidate_id"] for candidate in discovered["candidates"] if candidate["status"] == "skipped")

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/import-discovered",
        json={"candidates": [{"candidate_id": skipped_id}], "created_by": "user-1"},
    )

    assert response.status_code == 201
    assert response.json()["failed_count"] == 1
    assert response.json()["results"] == []
    assert response.json()["candidates"][0]["status"] == "skipped"
    assert response.json()["candidates"][0]["import_error"]
    app.dependency_overrides.clear()


def test_discover_sources_marks_general_web_candidates_for_manual_review(session, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service, "bocha_web_search", lambda **_: fake_general_web_bocha_response())

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/discover",
        json={"query": "new energy vehicle market policy", "count": 1, "created_by": "user-1"},
    )

    assert response.status_code == 201
    candidate = response.json()["candidates"][0]
    assert candidate["status"] == "candidate"
    assert candidate["metadata"]["quality"]["profile"] == "general_web"
    assert candidate["metadata"]["quality"]["import_policy"] == "manual_review"
    assert candidate["metadata"]["quality"]["default_selected"] is False
    app.dependency_overrides.clear()


def test_import_general_web_candidate_requires_quality_confirmation(session, monkeypatch):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service, "bocha_web_search", lambda **_: fake_general_web_bocha_response())
    discovered = client.post(f"/api/v1/research-tasks/{task.task_id}/sources/discover", json={"query": "new energy vehicle market", "count": 1}).json()
    candidate_id = discovered["candidates"][0]["candidate_id"]

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/import-discovered",
        json={"candidates": [{"candidate_id": candidate_id}], "created_by": "user-1"},
    )

    assert response.status_code == 201
    assert response.json()["imported_count"] == 0
    assert response.json()["failed_count"] == 1
    assert response.json()["results"] == []
    assert response.json()["candidates"][0]["status"] == "candidate"
    assert response.json()["candidates"][0]["import_error"]
    app.dependency_overrides.clear()


def test_import_general_web_candidate_allows_explicit_quality_confirmation(session, monkeypatch, tmp_path):
    app.dependency_overrides[get_db] = get_test_db(session)
    task = create_confirmed_task(session)
    monkeypatch.setattr(source_discovery_service, "bocha_web_search", lambda **_: fake_general_web_bocha_response())

    def fake_fetch_url(url: str) -> FetchedDocument:
        return FetchedDocument(
            final_url=url,
            content=b"<html><body><h1>Market report</h1><p>New energy vehicle market overview.</p></body></html>",
            content_type="text/html; charset=utf-8",
            status_code=200,
        )

    monkeypatch.setattr(source_ingestion_service, "fetch_url", fake_fetch_url)
    monkeypatch.setattr(source_ingestion_service, "resolve_storage_root", lambda: tmp_path)

    discovered = client.post(f"/api/v1/research-tasks/{task.task_id}/sources/discover", json={"query": "new energy vehicle market", "count": 1}).json()
    candidate_id = discovered["candidates"][0]["candidate_id"]

    response = client.post(
        f"/api/v1/research-tasks/{task.task_id}/sources/import-discovered",
        json={"candidates": [{"candidate_id": candidate_id, "quality_confirmed": True}], "created_by": "user-1"},
    )

    assert response.status_code == 201
    assert response.json()["imported_count"] == 1
    assert response.json()["failed_count"] == 0
    assert response.json()["results"][0]["source"]["status"] == "ready"
    assert response.json()["candidates"][0]["status"] == "imported"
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
