# F14 Agent 运行轨迹增量

## 1. 目标

F14 在既有 `agent_runs` 数据模型基础上，把第一阶段主链路中的 Agent 边界真实落库，并在任务详情页展示可追溯的 Agent 运行轨迹。

核心目标：

- 生成研究计划时记录 `ChiefArchitect` 运行结果。
- 资料发现、资料接入、证据抽取、报告初稿、图表草稿、引用溯源、质量门禁和版本导出写入对应 AgentRun。
- 新增任务级查询接口 `GET /api/v1/research-tasks/{task_id}/agent-runs`。
- 任务详情页展示 Agent 时间线、状态、交接对象、输入摘要、输出摘要和失败原因。
- AgentRun 摘要只保存计数、状态、ID、版本、格式和门禁结果等安全信息，不保存正文全文、证据全文、来源正文或 API Key。

## 2. 范围

### In Scope

- 后端新增 `AgentRunService`：
  - 统一创建 AgentRun。
  - 统一清洗摘要字段。
  - 自动裁剪过长字符串。
  - 对 `key`、`token`、`secret`、`password`、`authorization` 等敏感字段脱敏。
- 后端新增 schema 和 API：
  - `AgentRunRead`
  - `GET /api/v1/research-tasks/{task_id}/agent-runs`
- 运行记录接入：
  - `ChiefArchitect`：研究计划生成。
  - `DeepScout`：博查资料发现、候选导入、URL/文件资料接入。
  - `DataAnalyst`：证据抽取。
  - `LeadWriter`：报告初稿、引用溯源、版本导出。
  - `CodeWizard`：图表草稿建议。
  - `CriticMaster`：质量门禁。
- 前端任务详情页：
  - 展示 Agent 运行轨迹。
  - 展示中文状态文案。
  - 展示紧凑输入/输出摘要。
- 测试覆盖：
  - AgentRun 查询 API。
  - 生成计划后写入 ChiefArchitect 记录。
  - AgentRun 状态枚举按值存储。
  - 摘要脱敏和裁剪。
  - 前端 URL builder 与状态文案。

### Out of Scope

- 不重写现有编排为真正多 Agent 工作流引擎。
- 不新增实时流式日志或 WebSocket。
- 不把完整 prompt、模型响应全文、报告正文、证据正文或来源正文写入 AgentRun。
- 不替代 `operation_logs`、`workspace_artifacts`、`CitationTrace`、`ReviewRecord` 或 `ExportRecord` 的审计职责。

## 3. AgentRun 摘要规则

AgentRun 只保存面向审阅和排障的安全摘要：

- 允许保存：
  - `task_id`
  - `agent_id`
  - action 名称
  - 输入对象 ID
  - 输出对象 ID
  - 计数
  - 状态
  - 版本号
  - 模型名
  - 导出格式
  - 门禁评分
  - checksum
  - artifact id
- 不允许保存：
  - API Key
  - Authorization header
  - token / secret / password
  - 原始来源全文
  - 解析后正文全文
  - Evidence 正文全文
  - 报告 Markdown 全文
  - LLM prompt 全文
  - LLM response 全文

## 4. API

### 查询任务 Agent 运行轨迹

- **请求方式:** `GET`
- **路径:** `/api/v1/research-tasks/{task_id}/agent-runs`

响应为按创建时间升序排列的 AgentRun 列表：

```json
[
  {
    "run_id": "550e8400-e29b-41d4-a716-446655440000",
    "task_id": "550e8400-e29b-41d4-a716-446655440001",
    "agent_id": "ChiefArchitect",
    "input_summary": {
      "industry_name": "中国新能源汽车行业",
      "region": "中国",
      "time_range": "2021-2026",
      "research_goal_length": 24
    },
    "output_summary": {
      "model_name": "deepseek-v4-pro",
      "hypotheses_count": 5,
      "outline_section_count": 2,
      "stage_count": 1
    },
    "status": "succeeded",
    "failure_reason": null,
    "handoff_to": "HumanReviewer",
    "created_at": "2026-08-23T10:00:00Z",
    "updated_at": "2026-08-23T10:00:00Z"
  }
]
```

任务不存在时返回 `404`。

## 5. 前端行为

任务详情页新增 `Agent 运行轨迹` 区域：

- 空状态展示“暂无 Agent 运行记录”。
- 有记录时按时间线展示运行顺序。
- 每条记录展示：
  - Agent ID
  - 中文状态
  - 创建时间
  - 交接对象
  - 失败原因
  - 输入摘要
  - 输出摘要

该区域用于解释“系统做到了哪一步”，不替代资料接入页、报告页和导出工作台。

## 6. 验收

- 生成研究计划后，任务详情页能看到 `ChiefArchitect` 成功记录。
- 资料发现成功或失败后，能看到 `DeepScout` 记录。
- 接入 URL、上传文件或导入候选后，能看到 `DeepScout` 资料接入记录。
- 抽取证据后，能看到 `DataAnalyst` 记录。
- 生成报告初稿后，能看到 `LeadWriter` 记录；如生成图表草稿，还能看到 `CodeWizard` 记录。
- 生成引用溯源后，能看到 `LeadWriter` 引用溯源记录。
- 运行质量门禁后，能看到 `CriticMaster` 记录。
- 创建版本导出成功或被质量门禁阻断时，能看到 `LeadWriter` 导出记录。
- AgentRun 中不得出现 API Key、token、secret、正文全文或报告全文。
