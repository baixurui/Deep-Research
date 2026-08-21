from __future__ import annotations

from app.agents.definitions import AgentDefinition, build_agent_definitions
from app.core.config import settings


CHIEF_ARCHITECT_JSON_SCHEMA_PROMPT = """
只输出 JSON，不要输出 Markdown、代码围栏或解释文字。JSON 对象必须包含：
- hypotheses: 长度为 5 的数组，每项包含 id、statement、validation_path、failure_signals。
- outline: 对象，包含 sections 数组，每个章节至少绑定一个假设。
- agent_split: 对象，包含 ChiefArchitect、DeepScout、DataAnalyst、CodeWizard、LeadWriter、CriticMaster 的分工。
- stage_plan: 数组，每项包含 phase、label、owner_agent。
- handoff_to: 字符串，默认 HumanReviewer。
""".strip()


def build_messages(
    agent_id: str,
    context: dict,
    *,
    definitions: dict[str, AgentDefinition] | None = None,
) -> list[dict[str, str]]:
    agent_definitions = definitions or build_agent_definitions(
        qwen_model=settings.bailian_qwen_model,
        deepseek_model=settings.bailian_deepseek_model,
    )
    definition = agent_definitions[agent_id]
    system_prompt = definition.system_prompt
    if agent_id == "ChiefArchitect":
        system_prompt = f"{system_prompt}\n\n{CHIEF_ARCHITECT_JSON_SCHEMA_PROMPT}"
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": str(context)},
    ]
