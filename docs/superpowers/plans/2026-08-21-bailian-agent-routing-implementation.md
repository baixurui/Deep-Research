# 百炼 Agent 路由与真实 LLM 接入实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 将百炼平台的 OpenAI 兼容接口接入后端，让 `ChiefArchitect`、`DeepScout`、`DataAnalyst`、`CodeWizard`、`LeadWriter`、`CriticMaster` 六个 Agent 都通过真实模型调用执行，并按确认的路由规则使用 `qwen3.7-plus` 与 `deepseek-v4-pro`。

**架构：** 后端新增一层统一百炼客户端，所有 Agent 都通过同一条 OpenAI-compatible 请求路径访问模型。再增加一个 Agent 路由层，根据 `agent_id` 选择模型、提示词和输出解析方式。`TaskRunner` 继续保留为当前同步边界，不在本次计划里切到 Celery；这次只把真实 LLM 与六个 Agent 路由打通。

**技术栈：** Python 3.11+，FastAPI，httpx，Pydantic v2，pytest，百炼 OpenAI-compatible API，`qwen3.7-plus`，`deepseek-v4-pro`。

---

## 文件结构

### 百炼客户端与配置

**创建：**
- `backend/app/llm/bailian_client.py`  
  封装百炼 OpenAI-compatible 请求、响应解析和错误映射。
- `backend/tests/llm/test_bailian_client.py`  
  验证请求路径、模型名、Authorization 头和响应解析。

**修改：**
- `backend/app/core/config.py`  
  增加百炼相关环境变量：`BAILIAN_API_KEY`、`BAILIAN_BASE_URL`、`BAILIAN_QWEN_MODEL`、`BAILIAN_DEEPSEEK_MODEL`。
- `backend/.env.example`  
  保留 API Key 占位并补齐百炼配置。
- `README.md`  
  说明百炼 base URL 与本地环境变量填写方式。

### Agent 路由与提示词

**创建：**
- `backend/app/agents/contracts.py`  
  放置 `AgentRunResult`、`ChiefArchitectResult` 等共享结果结构。
- `backend/app/agents/definitions.py`  
  定义六个 Agent 的固定路由、模型名和系统提示词。
- `backend/app/agents/prompts.py`  
  构建六个 Agent 的消息列表和结构化输出提示。
- `backend/app/agents/router.py`  
  根据 `agent_id` 选择模型并执行百炼调用。
- `backend/tests/agents/test_router.py`  
  验证六个 Agent 都会命中正确模型。

### 规划服务接入

**修改：**
- `backend/app/services/planning_service.py`  
  去掉固定占位回退，改为读取 `ChiefArchitect` 的真实模型输出并持久化研究计划。
- `backend/tests/services/test_planning_service.py`  
  验证真实 Agent 输出能生成计划、写入数据库并保持状态流转。
- `backend/tests/api/test_research_plans.py`  
  验证 API 层仍然可以生成、读取和确认研究计划。

### 运行验收

**修改：**
- `frontend/` 相关文件不改动，但会用现有页面和 FastAPI docs 做人工浏览器验收。

---

## 任务 1：补齐百炼配置与客户端

**文件：**
- 创建：`backend/app/llm/bailian_client.py`
- 修改：`backend/app/core/config.py`
- 修改：`backend/.env.example`
- 修改：`README.md`
- 创建：`backend/tests/llm/test_bailian_client.py`

- [ ] **步骤 1：编写失败的测试**

```python
from __future__ import annotations

import json
import httpx
from app.core.config import Settings
from app.llm.bailian_client import BailianClient


def test_settings_expose_bailian_fields(monkeypatch):
    monkeypatch.setenv("BAILIAN_API_KEY", "test-key")
    monkeypatch.setenv("BAILIAN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    settings = Settings()

    assert settings.bailian_api_key == "test-key"
    assert settings.bailian_base_url.endswith("/compatible-mode/v1")
    assert settings.bailian_qwen_model == "qwen3.7-plus"
    assert settings.bailian_deepseek_model == "deepseek-v4-pro"


def test_client_posts_to_openai_compatible_endpoint():
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["headers"] = dict(request.headers)
        seen["body"] = json.loads(request.content.decode())
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    client = BailianClient(
        api_key="test-key",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        transport=httpx.MockTransport(handler),
    )

    response = client.chat_completion(
        model="deepseek-v4-pro",
        messages=[{"role": "user", "content": "hello"}],
    )

    assert seen["url"].endswith("/chat/completions")
    assert seen["body"]["model"] == "deepseek-v4-pro"
    assert response.content == "{}"
```

- [ ] **步骤 2：运行测试验证失败**

运行：`cd backend && python -m pytest tests/llm/test_bailian_client.py -q`

预期：失败，原因是 `Settings` 还没有百炼字段，`BailianClient` 还没有实现。

- [ ] **步骤 3：编写最少实现代码**

```python
from dataclasses import dataclass

import httpx


@dataclass
class BailianResponse:
    content: str
    raw: dict


@dataclass
class BailianClient:
    api_key: str
    base_url: str
    timeout: float = 60.0
    transport: httpx.BaseTransport | None = None

    def chat_completion(self, model: str, messages: list[dict[str, str]], temperature: float | None = None) -> BailianResponse:
        client = httpx.Client(base_url=self.base_url, timeout=self.timeout, transport=self.transport)
        payload = {"model": model, "messages": messages}
        if temperature is not None:
            payload["temperature"] = temperature
        response = client.post(
            "/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        return BailianResponse(content=data["choices"][0]["message"]["content"], raw=data)
```

同时把 `Settings` 扩展成百炼配置来源，并把 `backend/.env.example` 改成可直接复制填写的形式。

- [ ] **步骤 4：运行测试验证通过**

运行：`cd backend && python -m pytest tests/llm/test_bailian_client.py -q`

预期：PASS。

- [ ] **步骤 5：继续下一任务前的 checkpoint**

确认百炼配置、API Key 占位和兼容模式 base URL 已经可用。

---

## 任务 2：实现六个 Agent 路由与提示词

**文件：**
- 创建：`backend/app/agents/contracts.py`
- 创建：`backend/app/agents/definitions.py`
- 创建：`backend/app/agents/prompts.py`
- 创建：`backend/app/agents/router.py`
- 创建：`backend/tests/agents/test_router.py`

- [ ] **步骤 1：编写失败的测试**

```python
from __future__ import annotations

import json
import pytest
from app.agents.router import AgentRouter


@pytest.mark.parametrize(
    ("agent_id", "expected_model"),
    [
        ("ChiefArchitect", "deepseek-v4-pro"),
        ("DeepScout", "qwen3.7-plus"),
        ("DataAnalyst", "deepseek-v4-pro"),
        ("CodeWizard", "deepseek-v4-pro"),
        ("LeadWriter", "deepseek-v4-pro"),
        ("CriticMaster", "deepseek-v4-pro"),
    ],
)
def test_router_uses_expected_model(agent_id, expected_model, fake_bailian_client):
    router = AgentRouter(client=fake_bailian_client)
    result = router.run(agent_id, {"task_id": "task-1", "industry_name": "新能源"})

    assert result.model_name == expected_model
    assert result.agent_id == agent_id
```

- [ ] **步骤 2：运行测试验证失败**

运行：`cd backend && python -m pytest tests/agents/test_router.py -q`

预期：失败，原因是 Agent 定义、路由器和提示词构建器都还没有实现。

- [ ] **步骤 3：编写最少实现代码**

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class AgentDefinition:
    agent_id: str
    model_name: str
    system_prompt: str
```

```python
AGENT_DEFINITIONS = {
    "ChiefArchitect": AgentDefinition("ChiefArchitect", "deepseek-v4-pro", "..."),
    "DeepScout": AgentDefinition("DeepScout", "qwen3.7-plus", "..."),
    "DataAnalyst": AgentDefinition("DataAnalyst", "deepseek-v4-pro", "..."),
    "CodeWizard": AgentDefinition("CodeWizard", "deepseek-v4-pro", "..."),
    "LeadWriter": AgentDefinition("LeadWriter", "deepseek-v4-pro", "..."),
    "CriticMaster": AgentDefinition("CriticMaster", "deepseek-v4-pro", "..."),
}
```

```python
class AgentRouter:
    def __init__(self, client: BailianClient) -> None:
        self.client = client

    def run(self, agent_id: str, context: dict) -> AgentRunResult:
        definition = AGENT_DEFINITIONS[agent_id]
        messages = build_messages(agent_id, context)
        response = self.client.chat_completion(model=definition.model_name, messages=messages)
        return parse_agent_response(agent_id, definition.model_name, context, response)
```

`prompts.py` 负责把六个 Agent 的职责写成明确的 system prompt，并要求模型输出可解析 JSON。

- [ ] **步骤 4：运行测试验证通过**

运行：`cd backend && python -m pytest tests/agents/test_router.py -q`

预期：PASS。

- [ ] **步骤 5：继续下一任务前的 checkpoint**

确认六个 Agent 都已经通过同一条百炼路径接入，而且 `DeepScout` 的模型路由与其它 Agent 不同。

---

## 任务 3：把真实 Agent 输出接到研究计划流程

**文件：**
- 修改：`backend/app/services/planning_service.py`
- 创建：`backend/tests/services/test_planning_service.py`
- 修改：`backend/tests/api/test_research_plans.py`

- [ ] **步骤 1：编写失败的测试**

```python
from __future__ import annotations

import json
from uuid import UUID


def test_generate_plan_uses_real_chief_architect_output(client_with_session, created_task_id, monkeypatch):
    from app.agents.router import AgentRouter

    def fake_run(self, agent_id: str, context: dict):
        assert agent_id == "ChiefArchitect"
        return {
            "agent_id": "ChiefArchitect",
            "model_name": "deepseek-v4-pro",
            "task_id": context["task_id"],
            "status": "succeeded",
            "output": {
                "hypotheses": [{"id": 1, "statement": "假设 1", "validation_path": "...", "failure_signals": ["..."]}] * 5,
                "outline": {"sections": ["行业概览", "竞争格局"]},
                "agent_split": {"ChiefArchitect": "规划"},
                "stage_plan": [{"phase": "P1", "label": "来源采集"}],
                "handoff_to": "HumanReviewer",
            },
            "failure_reason": None,
        }

    monkeypatch.setattr(AgentRouter, "run", fake_run)

    response = client_with_session.post(f"/api/v1/research-tasks/{created_task_id}/plans")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "waiting_confirmation"
    assert len(body["hypotheses"]) == 5
```

- [ ] **步骤 2：运行测试验证失败**

运行：`cd backend && python -m pytest tests/services/test_planning_service.py tests/api/test_research_plans.py -q`

预期：失败，原因是 `PlanningService` 还在走占位回退，`ChiefArchitect` 还没有改成真实模型调用。

- [ ] **步骤 3：编写最少实现代码**

```python
class ChiefArchitect:
    def __init__(self, router: AgentRouter | None = None) -> None:
        self.router = router or AgentRouter.from_settings()

    def generate(self, task: ResearchTask) -> ChiefArchitectResult:
        result = self.router.run(
            "ChiefArchitect",
            {
                "task_id": str(task.task_id),
                "industry_name": task.industry_name,
                "region": task.region,
                "time_range": task.time_range,
                "research_goal": task.research_goal,
                "target_audience": task.target_audience,
                "exclusion_scope": task.exclusion_scope,
            },
        )
        return ChiefArchitectResult.model_validate(result["output"])
```

`PlanningService.generate_plan()` 直接消费 `ChiefArchitect` 的结构化结果，写入 `research_plans` 后把任务状态推进到 `waiting_confirmation`。

- [ ] **步骤 4：运行测试验证通过**

运行：`cd backend && python -m pytest tests/services/test_planning_service.py tests/api/test_research_plans.py -q`

预期：PASS。

- [ ] **步骤 5：运行后端回归**

运行：`cd backend && python -m pytest -q`

预期：全部后端测试通过，旧的任务创建、计划确认和终止接口保持不变。

---

## 任务 4：人工浏览器验收、整理首个 commit 并推送

**文件：**
- 修改：`README.md`（如本地运行说明需要补充）
- 不再新增业务文件

- [ ] **步骤 1：启动本地服务**

运行：

```bash
docker compose up -d
cd backend && python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

预期：FastAPI 服务启动，`/docs` 可访问。

- [ ] **步骤 2：人工浏览器验收**

在浏览器中打开 `http://127.0.0.1:8000/docs`，手动完成以下路径：

1. `POST /api/v1/research-tasks` 创建任务。
2. `POST /api/v1/research-tasks/{task_id}/plans` 生成研究计划。
3. `POST /api/v1/research-plans/{plan_id}/confirmations` 确认计划。
4. `GET /api/v1/research-plans/{plan_id}` 检查计划内容与状态。

预期：
- 6 个 Agent 的路由不报错。
- `ChiefArchitect` 生成的计划是结构化结果。
- `waiting_confirmation` 与 `ready_for_ingestion` 等状态流转正确。

- [ ] **步骤 3：整理首个 commit**

运行：

```bash
git add backend/app backend/tests backend/.env.example README.md docs/superpowers/specs/2026-08-21-bailian-agent-routing-design.md docs/superpowers/plans/2026-08-21-bailian-agent-routing-implementation.md
git commit -m "feat: add bailian agent routing"
```

预期：仓库出现第一条可追踪提交。

- [ ] **步骤 4：推送到远程仓库**

运行：

```bash
git remote add origin https://github.com/baixurui/Deep-Research.git
git push -u origin main
```

预期：首个提交推送到远程仓库。

- [ ] **步骤 5：最终验收记录**

确认本次变更已经覆盖百炼接入、六个 Agent 路由、`ChiefArchitect` 真实 LLM 调用、人工浏览器验收、首个 commit 和远程推送，不再保留占位实现。

---

## 自检

- [ ] 计划覆盖了百炼客户端、Agent 路由、规划服务、测试、人工浏览器验收和推送流程。
- [ ] 没有出现 `TODO`、`待定`、`后续实现`、`补充细节` 这类占位符。
- [ ] 所有步骤都对应了实际文件和实际测试命令。
- [ ] `DeepScout` 与其余 5 个 Agent 的模型路由一致，且与用户确认结果一致。
- [ ] `TaskRunner` 的同步边界被保留，没有在本次计划里误扩展 Celery。
- [ ] 计划可由一个实现计划完整覆盖，不需要拆成更小的独立子项目。

---

## 交接

计划已完成并保存到 `docs/superpowers/plans/2026-08-21-bailian-agent-routing-implementation.md`。两种执行方式：

1. **子代理驱动（推荐）** - 每个任务调度一个新的子代理，任务间进行审查，适合把配置、路由、规划服务和验收分开推进。
2. **内联执行** - 在当前会话中使用 `executing-plans` 按任务推进，适合你想一轮一轮看结果。

**选哪种方式？**