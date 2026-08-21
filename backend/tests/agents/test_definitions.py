from app.agents.definitions import build_agent_definitions


def test_agent_definitions_use_configured_models():
    definitions = build_agent_definitions(qwen_model="qwen-custom", deepseek_model="deepseek-custom")

    assert definitions["DeepScout"].model_name == "qwen-custom"
    assert definitions["ChiefArchitect"].model_name == "deepseek-custom"
    assert definitions["CriticMaster"].model_name == "deepseek-custom"
