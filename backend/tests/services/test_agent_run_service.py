from __future__ import annotations

from app.models.research_task import ResearchTask
from app.services.agent_run_service import AgentRunService, MAX_SUMMARY_STRING_LENGTH


def test_record_agent_run_redacts_sensitive_summary_fields(session):
    task = ResearchTask(
        industry_name="新能源",
        region="中国",
        time_range="2024-2025",
        research_goal="评估行业机会",
        target_audience="投资团队",
        exclusion_scope="不包含海外市场",
        created_by="user-1",
    )
    session.add(task)
    session.commit()

    run = AgentRunService(session).record(
        task=task,
        agent_id="DeepScout",
        input_summary={"query": "新能源汽车", "api_key": "secret-value"},
        output_summary={"token": "secret-token", "long_text": "x" * (MAX_SUMMARY_STRING_LENGTH + 20)},
        status="completed",
    )
    session.commit()

    assert run.status.value == "succeeded"
    assert run.input_summary["api_key"] == "[redacted]"
    assert run.output_summary["token"] == "[redacted]"
    assert len(run.output_summary["long_text"]) == MAX_SUMMARY_STRING_LENGTH + 3
