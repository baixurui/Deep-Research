from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_returns_ok_without_database_dependency():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_local_frontend_origin_is_allowed_for_browser_api_requests():
    response = client.options(
        "/api/v1/research-tasks",
        headers={
            "Origin": "http://127.0.0.1:3000",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:3000"
