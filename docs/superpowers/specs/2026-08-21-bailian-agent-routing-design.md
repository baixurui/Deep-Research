# 百炼 Agent 路由与真实 LLM 接入设计

> **面向 AI 代理的工作者：** 本设计是后续实现的输入。实现时请使用 `superpowers:subagent-driven-development` 或 `superpowers:executing-plans` 逐任务推进，不要跳过测试。

**目标：** 将百炼平台的 OpenAI 兼容接口接入后端，并让 `ChiefArchitect`、`DeepScout`、`DataAnalyst`、`CodeWizard`、`LeadWriter`、`CriticMaster` 六个 Agent 都通过真实模型调用执行，其中 `DeepScout` 使用 `qwen3.7-plus`，其余 Agent 使用 `deepseek-v4-pro`。

**架构：** 后端增加一层统一 LLM 适配器，默认通过百炼 OpenAI 兼容模式发送请求。Agent 层不直接拼接 HTTP 请求，而是通过统一路由表选择模型和提示词模板，再由适配器完成调用。现有 `TaskRunner` 继续保留为同步边界，不在本次设计中切换 Celery 执行模式。

**技术栈：** FastAPI，Python 3.11+，百炼 OpenAI-compatible API，`qwen3.7-plus`，`deepseek-v4-pro`，pytest，httpx。

---

## 1. 背景与范围

当前项目已经完成第一阶段的骨架搭建，但 Agent 仍是占位实现：`ChiefArchitect` 以固定假设清单返回结果，`TaskRunner` 只是同步透传，尚未接入真实 LLM。本设计只解决“真实模型接入 + 六个 Agent 路由 + 首次计划生成链路可运行”这一层，不扩展到 Celery 生产队列、长链路任务编排、资料接入或报告生成。

### 1.1 本次要实现的能力

- 通过百炼平台的 OpenAI 兼容接口调用模型。
- 为六个 Agent 建立可维护的模型路由。
- 让 `ChiefArchitect` 从真实模型输出研究计划结构，而不是固定占位数据。
- 为后续其它 Agent 真实调用预留同一套适配层。

### 1.2 本次不做的事情

- 不切换 `TaskRunner` 到 Celery 执行模式。
- 不实现资料接入、证据池、报告正文和图表渲染。
- 不改前端业务流程。
- 不增加多 provider 动态切换界面。

---

## 2. 选型结论

### 2.1 百炼兼容模式作为统一接入点

后端只接入一个百炼兼容客户端，所有 Agent 都通过这一层访问模型。这样做的理由是：

- 兼容 OpenAI 风格请求，后端抽象成本低。
- 只需要一个 `base_url` 和一个 API Key 占位，就能覆盖全部 Agent。
- 后续如果模型名称变化，只需要改配置和路由表，不用改业务服务。

### 2.2 模型路由规则

用户已经确认的路由规则是：

- `DeepScout` 使用 `qwen3.7-plus`。
- `ChiefArchitect`、`DataAnalyst`、`CodeWizard`、`LeadWriter`、`CriticMaster` 使用 `deepseek-v4-pro`。

这条规则的设计意图是：

- 搜索和资料发现阶段走 Qwen。
- 规划、分析、写作和审核阶段走 DeepSeek。
- 所有 Agent 都是真实接入，不再保留占位返回。

### 2.3 环境变量约定

后端环境变量保留以下最小集：

- `BAILIAN_API_KEY`：用户自行填写，占位保留。
- `BAILIAN_BASE_URL`：默认百炼兼容模式地址。
- `BAILIAN_QWEN_MODEL`：默认 `qwen3.7-plus`。
- `BAILIAN_DEEPSEEK_MODEL`：默认 `deepseek-v4-pro`。
- `TASK_RUNNER`：继续保留 `sync` 作为第一阶段默认值。

推荐默认 `base_url`：

```text
https://dashscope.aliyuncs.com/compatible-mode/v1
```

---

## 3. 目标架构

### 3.1 分层

后端建议拆成三层：

- **LLM 适配层**：封装百炼请求、超时、返回解析和错误映射。
- **Agent 路由层**：根据 `agent_id` 选择模型、系统提示和输出 schema。
- **业务服务层**：`planning_service` 等现有服务只依赖 Agent 路由层，不关心具体模型和 HTTP 细节。

### 3.2 建议文件边界

本设计建议新增或调整以下文件职责：

- `backend/app/llm/bailian_client.py`：封装百炼兼容 API 调用。
- `backend/app/agents/definitions.py`：定义六个 Agent 的路由配置、模型名和提示词入口。
- `backend/app/agents/router.py`：按 `agent_id` 选择 Agent 定义并执行。
- `backend/app/agents/chief_architect.py`：保留对 `ChiefArchitect` 的业务封装，内部调用路由层。
- `backend/app/services/planning_service.py`：改为调用真实 Agent 路由结果，不再依赖固定占位返回。
- `backend/tests/...`：补充模型路由、客户端调用和规划服务测试。

### 3.3 数据流

```text
API 请求
  → planning_service
    → agent router
      → bailian client
        → 百炼 OpenAI-compatible API
      ← 结构化响应
    ← Agent 结果
  ← ResearchPlan / Confirmation 响应
```

关键约束：业务服务只接收结构化结果，不直接接触原始 HTTP 响应。

---

## 4. Agent 路由设计

### 4.1 Agent 标识

系统内部保留六个固定 `agent_id`：

- `ChiefArchitect`
- `DeepScout`
- `DataAnalyst`
- `CodeWizard`
- `LeadWriter`
- `CriticMaster`

### 4.2 路由规则

| Agent | 模型 | 主要阶段 |
|---|---|---|
| ChiefArchitect | `deepseek-v4-pro` | 研究计划、假设、阶段编排 |
| DeepScout | `qwen3.7-plus` | 搜索、资料发现、来源整理 |
| DataAnalyst | `deepseek-v4-pro` | 抽取事实、指标、关系 |
| CodeWizard | `deepseek-v4-pro` | 图表与可视化规格生成 |
| LeadWriter | `deepseek-v4-pro` | 报告初稿写作 |
| CriticMaster | `deepseek-v4-pro` | 质量审核、冲突检查 |

### 4.3 路由输出结构

每个 Agent 的执行结果统一返回以下信息：

- `agent_id`
- `model_name`
- `task_id`
- `status`
- `output`
- `handoff_to`
- `failure_reason`
- `raw_response_id` 或等效追踪字段

这样做的目的不是让所有 Agent 使用完全同一种业务输出，而是让业务层有一致的执行外壳，便于后续审计和测试。

### 4.4 结构化输出原则

- `ChiefArchitect` 必须输出可解析的研究计划结构。
- `DeepScout` 必须输出来源卡和覆盖缺口。
- `DataAnalyst` 必须输出结构化事实、指标和关系。
- `CodeWizard` 必须输出图表或表格规格。
- `LeadWriter` 必须输出章节草稿与摘要。
- `CriticMaster` 必须输出问题清单和质量结论。

如果模型返回无法解析的文本，路由层应标记失败，而不是把文本原样塞回业务对象。

---

## 5. 百炼适配层设计

### 5.1 适配器职责

百炼适配层负责：

- 组装兼容 OpenAI 风格的请求。
- 注入 API Key 和 base URL。
- 发送模型请求。
- 解析模型响应。
- 标记请求失败原因。

### 5.2 请求形态

适配层建议支持以下最小能力：

- `messages` 列表输入。
- `model` 选择。
- `temperature` 可选。
- `timeout` 可选。
- 结构化返回原始响应和解析后的文本内容。

### 5.3 错误处理

适配层应明确区分：

- 缺少 API Key。
- base URL 不可达。
- 模型名无效。
- 超时。
- 解析失败。

业务层只需要看到稳定的失败状态和 `failure_reason`，不需要处理底层 HTTP 异常细节。

---

## 6. ChiefArchitect 真实接入设计

### 6.1 职责变化

`ChiefArchitect` 不再返回固定的五个假设占位符，而是：

- 读取任务上下文。
- 组织研究目标、范围和约束。
- 调用百炼模型生成研究计划结构。
- 产出假设清单、章节大纲、阶段编排和交接目标。

### 6.2 输出要求

`ChiefArchitect` 的输出需要满足当前项目的既有约束：

- 必须有 5 个假设。
- 每个章节都要绑定至少一个假设。
- 每个假设都要带验证路径和失败信号。
- 信息不足时必须返回明确的阻断或澄清状态。

### 6.3 向下游的影响

规划服务仍然保持现有接口语义：

- 生成计划后写入 `research_plans`。
- 任务状态进入等待确认。
- 用户确认、修改或终止的 API 不变。

区别只是计划内容由真实 LLM 生成，不再是固定模板。

---

## 7. 失败与回退策略

### 7.1 失败策略

如果任一 Agent 执行失败：

- 记录 `failure_reason`。
- 标记对应 `agent_run` 为失败。
- 规划服务返回明确失败状态。
- 不生成半截计划对象。

### 7.2 回退策略

本次设计不引入“假数据兜底继续运行”的策略。真实接入阶段应优先暴露错误，避免把模型失败伪装成成功。

### 7.3 可恢复性

同一任务可以重试生成计划；重试时仍然走同一条路由和同一套适配层，不需要切换代码路径。

---

## 8. 测试策略

### 8.1 单元测试

需要补三类测试：

- 百炼客户端测试：验证请求组装、base URL、模型名和错误映射。
- Agent 路由测试：验证六个 Agent 会命中正确模型。
- Planning service 测试：验证真实 Agent 结果能写入计划并返回给 API。

### 8.2 集成测试

如果测试环境允许，可再补一组基于 mock transport 的集成测试，验证：

- `ChiefArchitect` 通过真实路由生成计划。
- 计划对象的 `hypotheses`、`outline`、`stage_plan` 和 `handoff_to` 按 schema 返回。
- 缺少 `BAILIAN_API_KEY` 时能报出明确错误。

### 8.3 验收标准

本设计完成后，至少满足：

- 六个 Agent 都不再依赖占位返回。
- `DeepScout` 和其他 Agent 的模型分流符合用户确认规则。
- `ChiefArchitect` 的计划生成通过真实 LLM 路径运行。
- 业务 API 表现不回退。

---

## 9. 不纳入本次设计的内容

以下内容不在本设计范围内：

- 多 provider 动态切换 UI。
- Celery Worker 生产部署。
- Redis 队列编排。
- 流式输出。
- Agent 并发编排。
- 资料接入和证据链。
- 报告正文和图表产物。

这些能力后续可以继续沿着同一套路由层扩展，但不应混入本次接入。

---

## 10. 规格自检

- 没有 `TODO`、`待定`、`后续实现` 这类占位符。
- 模型路由与用户确认结果一致：搜索用 `qwen3.7-plus`，其余用 `deepseek-v4-pro`。
- `ChiefArchitect` 已明确从占位实现切换到真实 LLM 接入。
- `TaskRunner` 的同步边界没有被本设计破坏。
- 失败处理、测试和不纳入范围都已写清楚。

---

## 11. 下一步

请用户审查本设计。确认后，再写实现计划并进入代码修改。