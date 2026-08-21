from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AgentDefinition:
    agent_id: str
    model_name: str
    system_prompt: str


def build_agent_definitions(*, qwen_model: str, deepseek_model: str) -> dict[str, AgentDefinition]:
    return {
        "ChiefArchitect": AgentDefinition(
            agent_id="ChiefArchitect",
            model_name=deepseek_model,
            system_prompt="你是假设驱动的研究总架构师，负责输出可解析 JSON。",
        ),
        "DeepScout": AgentDefinition(
            agent_id="DeepScout",
            model_name=qwen_model,
            system_prompt="你是资料搜集与来源分层 Agent，负责输出可解析 JSON。",
        ),
        "DataAnalyst": AgentDefinition(
            agent_id="DataAnalyst",
            model_name=deepseek_model,
            system_prompt="你是结构化抽取与关系整理 Agent，负责输出可解析 JSON。",
        ),
        "CodeWizard": AgentDefinition(
            agent_id="CodeWizard",
            model_name=deepseek_model,
            system_prompt="你是受控可视化生成 Agent，负责输出可解析 JSON。",
        ),
        "LeadWriter": AgentDefinition(
            agent_id="LeadWriter",
            model_name=deepseek_model,
            system_prompt="你是证据约束下的报告生成 Agent，负责输出可解析 JSON。",
        ),
        "CriticMaster": AgentDefinition(
            agent_id="CriticMaster",
            model_name=deepseek_model,
            system_prompt="你是对抗式质量门禁 Agent，负责输出可解析 JSON。",
        ),
    }
