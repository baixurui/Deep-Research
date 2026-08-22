# 行业信息助手 V1 第一阶段 API 文档

## 1. 设计原则

本文件只覆盖 V1 第一阶段的 `F0 / F1 / F2`，不包含资料接入、报告生成、图表生成、质量门禁和版本导出的接口。

API 设计遵循以下原则：

- 每个接口只服务一个明确动作。
- 所有关键操作都必须能追溯到 `task_id`。
- 返回值必须包含状态字段和必要的失败原因。
- 未确认研究计划前，不得进入后续资料接入。
- 本文档是接口契约文档，不是完整 `OpenAPI`。

---

## 2. 创建研究任务

### 基本信息

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks`
- **Content-Type:** `application/json`

### 请求参数

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `industry_name` | string | 是 | 行业名称 |
| `region` | string | 是 | 研究地区 |
| `time_range` | string | 是 | 研究时间范围 |
| `research_goal` | string | 是 | 研究目的 |
| `target_audience` | string | 是 | 目标读者 |
| `exclusion_scope` | string | 是 | 排除范围 |

### 请求示例

```json
{
  "industry_name": "中国新能源汽车行业",
  "region": "中国",
  "time_range": "2021-2026",
  "research_goal": "判断行业进入机会与主要风险",
  "target_audience": "内部研究员和报告负责人",
  "exclusion_scope": "不生成投资建议，不采集非授权研报全文"
}
```

### 响应示例

```json
{
  "task_id": "task_001",
  "workspace_id": "workspace_001",
  "status": "planning",
  "message": "research task created"
}
```

### 规则

- 缺少必填字段时返回失败。
- 创建任务成功后必须初始化 `Shared Workspace`。
- 创建成功后任务状态进入 `planning`。

---

## 3. 查询研究任务

### 基本信息

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}`

### 响应示例

```json
{
  "task_id": "task_001",
  "industry_name": "中国新能源汽车行业",
  "status": "waiting_confirmation",
  "workspace_id": "workspace_001"
}
```

### 规则

- `task_id` 不存在时返回未找到。
- 响应必须包含任务当前状态和关联工作区。

---

## 4. 查询 Shared Workspace

### 基本信息

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/shared-workspaces/{workspace_id}`

### 响应示例

```json
{
  "workspace_id": "workspace_001",
  "task_id": "task_001",
  "pool_statuses": {
    "source": "empty",
    "evidence": "empty",
    "draft": "empty",
    "chart": "empty",
    "review": "empty"
  },
  "source_pool_status": "empty",
  "evidence_pool_status": "empty",
  "draft_pool_status": "empty",
  "chart_pool_status": "empty",
  "review_record_status": "empty",
  "init_status": "ready",
  "failure_reason": null,
  "created_at": "2026-08-22T10:00:00Z",
  "updated_at": "2026-08-22T10:00:00Z"
}
```

### 规则

- 所有池状态必须可查。
- 工作区初始化失败时应返回 `failure_reason`。
- 工作区未初始化完成前，生成研究计划接口必须返回 `409 Conflict`。

---

## 5. 生成研究计划

### 基本信息

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/plans`

### 响应示例

```json
{
  "plan_id": "plan_001",
  "task_id": "task_001",
  "hypotheses": [
    {
      "id": 1,
      "statement": "示例假设",
      "validation_path": "示例验证路径",
      "failure_signals": ["示例失败信号"]
    }
  ],
  "outline": {
    "sections": ["行业概览"]
  },
  "agent_split": {
    "ChiefArchitect": "生成研究计划"
  },
  "stage_plan": [
    {
      "phase": "planning",
      "label": "计划生成",
      "owner_agent": "ChiefArchitect"
    }
  ],
  "handoff_to": "HumanReviewer",
  "status": "waiting_confirmation",
  "created_at": "2026-08-22T10:00:00Z",
  "updated_at": "2026-08-22T10:00:00Z"
}
```

### 规则

- 由 `ChiefArchitect` 生成计划。
- `ChiefArchitect` 通过百炼平台的 OpenAI 兼容接口调用真实模型。
- `DeepScout` 使用 `qwen3.7-plus`，其余 5 个 Agent 使用 `deepseek-v4-pro`。
- 计划必须包含固定 5 个假设。
- 计划必须生成报告大纲和 Agent 分工。
- 信息不足时返回 `needs_human_clarification`。
- 关键输入缺失时返回 `blocked_by_missing_input`。

---

## 6. 确认研究计划

### 基本信息

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-plans/{plan_id}/confirmations`
- **Content-Type:** `application/json`

### 请求参数

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `action` | string | 是 | `confirm`、`modify` 或 `terminate` |
| `comment` | string | 否 | 用户说明 |
| `confirmed_by` | string | 是 | 确认人标识 |

### 请求示例

```json
{
  "action": "confirm",
  "comment": "计划可进入下一阶段",
  "confirmed_by": "user-1"
}
```

### 响应示例

```json
{
  "confirmation_id": "confirmation_001",
  "plan_id": "plan_001",
  "task_id": "task_001",
  "action": "confirm",
  "comment": "计划可进入下一阶段",
  "confirmed_by": "user-1",
  "next_status": "ready_for_ingestion",
  "confirmed_at": "2026-08-22T10:05:00Z"
}
```

### 规则

- `action` 只能是 `confirm`、`modify` 或 `terminate`。
- `confirm` 后允许后续进入资料接入。
- `modify` 后保存修改意见，并重新进入计划待确认。
- `terminate` 后任务进入终止状态。
- 未确认计划前不得进入资料接入。

---

## 7. 终止研究任务

### 基本信息

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/terminate`
- **Content-Type:** `application/json`

### 请求示例

```json
{
  "reason": "用户终止研究计划"
}
```

### 响应示例

```json
{
  "task_id": "task_001",
  "status": "cancelled",
  "message": "research task cancelled"
}
```

### 规则

- 终止必须保留原因。
- 终止后不得继续生成计划或进入后续流程。

---

## 8. 错误码

| 错误码 | 场景 | 处理建议 |
|---|---|---|
| `TASK_REQUIRED_FIELD_MISSING` | 任务必填字段缺失 | 补充字段后重新提交 |
| `TASK_NOT_FOUND` | 任务不存在 | 检查 `task_id` |
| `WORKSPACE_INIT_FAILED` | 工作区初始化失败 | 查看 `failure_reason` 后重试 |
| `PLAN_INPUT_INSUFFICIENT` | 计划输入不足 | 补充研究目标或范围 |
| `PLAN_NOT_CONFIRMED` | 计划未确认 | 先确认、修改或终止计划 |
| `INVALID_CONFIRMATION_ACTION` | 确认动作非法 | 使用 `confirm`、`modify` 或 `terminate` |

---

## 9. 状态流转约束

```text
created → planning → waiting_confirmation → ready_for_ingestion
```

失败状态包括：

- `workspace_init_failed`
- `needs_human_clarification`
- `blocked_by_missing_input`
- `cancelled`

第一阶段只允许流转到 `ready_for_ingestion`，不在本阶段实现资料接入。
