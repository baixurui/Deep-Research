from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.api.v1 import jobs
from app.main import app


def test_get_job_status_returns_celery_state(monkeypatch):
    async_result = Mock(state="SUCCESS", result={"plan_id": "plan-1", "status": "waiting_confirmation"})
    monkeypatch.setattr(jobs, "AsyncResult", lambda job_id, app: async_result)

    response = TestClient(app).get("/api/v1/jobs/job-123")

    assert response.status_code == 200
    assert response.json() == {
        "job_id": "job-123",
        "status": "succeeded",
        "result": {"plan_id": "plan-1", "status": "waiting_confirmation"},
    }
