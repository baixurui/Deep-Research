from app.agents.prompts import build_messages


def test_chief_architect_prompt_requires_strict_json_plan_schema():
    messages = build_messages("ChiefArchitect", {"task_id": "550e8400-e29b-41d4-a716-446655440000"})
    combined = "\n".join(message["content"] for message in messages)

    assert "只输出 JSON" in combined
    assert "hypotheses" in combined
    assert "outline" in combined
    assert "agent_split" in combined
    assert "stage_plan" in combined
    assert "handoff_to" in combined
