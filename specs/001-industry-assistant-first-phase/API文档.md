# 行业信息助手 V1 第一阶段 API 文档

## 1. 设计原则

本文件覆盖 V1 第一阶段的 `F0 / F1 / F2` 主流程，以及已实现的 `F3` 资料接入、`F4` 来源与证据表、`F5` 报告初稿、`F6` 引用溯源、`F7` 质量门禁、`F8` 人审修订、`F9` 版本导出、`F10` 博查资料发现、`F11` 资料质量增强、`F12` 资料发现导入护栏、`F13` DOCX 发布级导出、`F14` Agent 运行轨迹、`F15` PDF/PPTX 发布级导出、`F16` 图表资产落地、`F17` 首页任务工作台，以及 `V2-01` 报告模板体系、`V2-02` 模板感知资料发现、`V2-03` 交互式证据图谱、`V2-04` 图谱导出与交付包集成、`V2-05` 模板图表库、`V2-06` 图表解释增强、`V2-07` 图表编辑增强增量。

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
| `report_template` | string | 否 | 报告模板，支持 `industry_entry`、`competitive_scan`、`policy_impact`，默认 `industry_entry` |

### 请求示例

```json
{
  "industry_name": "中国新能源汽车行业",
  "region": "中国",
  "time_range": "2021-2026",
  "research_goal": "判断行业进入机会与主要风险",
  "target_audience": "内部研究员和报告负责人",
  "exclusion_scope": "不生成投资建议，不采集非授权研报全文",
  "report_template": "industry_entry"
}
```

### 响应示例

```json
{
  "task_id": "task_001",
  "workspace_id": "workspace_001",
  "report_template": "industry_entry",
  "status": "planning",
  "message": "research task created"
}
```

### 规则

- 缺少必填字段时返回失败。
- 创建任务成功后必须初始化 `Shared Workspace`。
- 创建成功后任务状态进入 `planning`。
- 未传 `report_template` 时使用 `industry_entry`，传入非法模板值时返回校验失败。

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
  "report_template": "industry_entry",
  "status": "waiting_confirmation",
  "workspace_id": "workspace_001"
}
```

### 规则

- `task_id` 不存在时返回未找到。
- 响应必须包含任务当前状态和关联工作区。

---

## 3A. 查询研究任务列表与首页摘要

### 基本信息

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks`

按创建时间倒序返回任务列表。F17 后，每个任务会包含首页任务工作台所需的 `workflow_summary`。

### 响应字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `task_id` | uuid | 研究任务 ID |
| `workspace_id` | uuid/null | 关联 Shared Workspace |
| `industry_name` | string | 行业名称 |
| `region` | string | 研究地区 |
| `time_range` | string | 研究时间范围 |
| `report_template` | string | 报告模板 |
| `status` | string | 任务状态 |
| `created_at` | datetime/null | 创建时间 |
| `updated_at` | datetime/null | 更新时间 |
| `workflow_summary` | object | 首页工作台摘要 |

`workflow_summary` 关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `stage` | string | 当前阶段 key，例如 `plan_confirmation`、`source_ingestion`、`draft_generation`、`delivered` |
| `stage_label` | string | 中文阶段标签 |
| `progress_percent` | number | 首页展示用流程进度，范围 0-100 |
| `workspace` | object | 工作区初始化状态和五类池状态 |
| `counts` | object | 来源、可用来源、证据、草稿、图表、引用、质量门禁、导出和 AgentRun 计数 |
| `latest` | object | 最新计划、草稿、质量门禁和导出对象的 ID、状态、版本或评分 |
| `next_step` | object | 下一步动作 |

`next_step` 关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `key` | string | 动作 key，例如 `confirm_plan`、`extract_evidence`、`create_export` |
| `label` | string | 首页按钮文本 |
| `description` | string | 下一步说明 |
| `target` | string | 前端路由目标：`task_detail`、`plan_confirmation`、`ingestion` 或 `draft` |
| `target_id` | uuid/null | 目标对象 ID，计划确认页使用 `plan_id` |
| `blocked` | boolean | 是否为阻断型动作 |

### 规则

- 列表摘要只读取既有任务、工作区、计划、来源、证据、草稿、引用、质量门禁、导出和 AgentRun 记录，不创建业务产物。
- 下一步动作按主链路计算：计划确认 → 资料接入 → 证据抽取 → 报告初稿 → 质量门禁/人审 → 版本导出 → 交付包查看。
- 工作区未就绪、任务终止或计划未确认时，摘要必须明确给出阻断状态。

---

## 3B. 查询报告模板目录

### 基本信息

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/report-templates`

返回创建任务页和后端报告生成共用的模板目录。

### 响应字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `key` | string | 模板 key：`industry_entry`、`competitive_scan` 或 `policy_impact` |
| `name` | string | 中文模板名称 |
| `description` | string | 模板用途说明 |
| `title_suffix` | string | 报告标题后缀 |
| `version` | string | 模板版本 |
| `recommended_subjects` | array | 推荐证据主题 |
| `sections` | array | 章节模板，包含 `section_id`、`title`、`subjects`、`min_evidence` |
| `chart_recipe_ids` | array | 图表建议 recipe |
| `chart_recipes` | array | V2-05 后返回完整图表 recipe 元数据，包含 `chart_id`、`chart_type`、`title`、`description`、`subjects`、`numeric_only`、`min_points`、`limit` 和 `require_trend` |

### 规则

- 前端可使用该接口渲染模板目录或校验本地模板文案。
- 报告生成以任务上的 `report_template` 为准。
- 历史任务无模板字段时经迁移默认使用 `industry_entry`。

---

## 3C. 查询模板图表库

### 基本信息

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/report-chart-recipes`
- **可选查询参数:** `report_template=industry_entry|competitive_scan|policy_impact`

返回后端报告生成可使用的图表 recipe 目录。未传 `report_template` 时返回全部 recipe；传入模板时只返回该模板声明的图表 recipe。

### 响应字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `chart_id` | string | 图表 recipe ID，也是报告初稿 `chart_suggestions[].chart_id` 的匹配键 |
| `chart_type` | string | 图表类型，当前包括 `table`、`line`、`bar`、`network` |
| `title` | string | 图表中文标题 |
| `description` | string | 图表用途说明 |
| `subjects` | array | 优先匹配的证据主题；为空表示不限定主题 |
| `numeric_only` | boolean | 是否要求证据具备结构化数值 |
| `min_points` | number | 生成该图表所需的最低数据点数量 |
| `limit` | number | 该图表最多纳入的数据点数量 |
| `require_trend` | boolean | 是否要求多期或多点趋势信号 |

### 规则

- 图表库接口只读取模板和 recipe 目录，不要求 Shared Workspace 已初始化。
- 报告初稿页用该接口把模板期望图表与当前草稿 `chart_suggestions` 对齐，展示已生成和待补数据状态。
- `chart_suggestions` 仍由报告生成链路根据证据池、模板 `chart_recipe_ids` 和 recipe 数据门槛生成。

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

## 8. 资料接入

### 查询接入策略

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/source-policies`

返回支持文件类型、大小限制、受限 URL 关键词和白名单来源。

### 查询任务来源池

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/sources`

返回当前任务已登记来源列表。

### 接入单个 URL

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/sources/url`
- **Content-Type:** `application/json`

请求体核心字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `source_url` | string | 是 | 待采集 URL |
| `source_type` | string | 是 | `url`、`whitelist`、`official_api` 或 `authorized_database` |
| `source_name` | string | 否 | 来源名称 |
| `publisher` | string | 否 | 发布机构 |
| `license_status` | string | 是 | 授权状态 |
| `tier` | string | 否 | 来源层级 |
| `created_by` | string | 是 | 创建人 |

### 批量接入 URL

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/sources/batch`
- **Content-Type:** `application/json`

请求体：

```json
{
  "sources": [
    {
      "source_url": "https://example.com/report",
      "source_type": "url",
      "license_status": "public",
      "created_by": "local-user"
    }
  ]
}
```

### 上传授权文件

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/sources/files`
- **Content-Type:** `multipart/form-data`

关键表单字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `file` | file | 是 | 上传文件 |
| `source_name` | string | 否 | 来源名称 |
| `publisher` | string | 否 | 发布机构 |
| `license_status` | string | 是 | 默认 `user_uploaded` |
| `tier` | string | 是 | 默认 `tier_2` |
| `authorization_confirmed` | boolean | 是 | 必须确认为 `true` |

### 资料接入规则

- 最新研究计划必须已确认。
- URL 接入会拒绝本机、内网、登录、验证码、付费墙等受限来源。
- 文件支持 `PDF / DOCX / XLSX / CSV / PPTX / TXT / Markdown`。
- 接入成功后写入 `sources`、`raw_source_snapshot` 和 `parsed_document`。
- 来源池状态会同步更新到 Shared Workspace。

---

## 9. 证据池

### 查询任务证据池

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/evidence`

可选查询参数：

| 参数 | 类型 | 说明 |
|---|---|---|
| `source_id` | uuid | 按来源过滤 |
| `status` | string | 按证据状态过滤 |
| `subject` | string | 按主题过滤 |

### 查询单一来源证据

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/sources/{source_id}/evidence`

返回指定来源已抽取的证据列表。

### 抽取证据

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/evidence/extract`
- **Content-Type:** `application/json`

请求体：

```json
{
  "source_ids": null,
  "force": false,
  "created_by": "local-user"
}
```

响应核心字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `evidence_count` | number | 当前任务证据总数 |
| `created_count` | number | 本次新增证据数 |
| `skipped_count` | number | 本次因 fingerprint 重复跳过数 |
| `sources_scanned` | number | 本次扫描来源数 |
| `sources_without_text` | number | 未抽取出文本或证据的来源数 |
| `evidence` | array | 当前任务证据列表 |

### 证据池规则

- 只扫描 `ready` 状态来源。
- 默认扫描当前任务下所有可用来源。
- `force=true` 时删除所选来源旧证据后重抽。
- 抽取成功后写入 `evidence_snapshot` artifact 和 `evidence_extracted` 操作日志。
- 有证据时 `evidence_pool_status` 更新为 `active`；无证据时更新为 `blocked`。

## 10. 报告初稿

### 查询任务报告初稿列表

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts`

按版本倒序返回当前任务的报告初稿列表。

### 查询最新报告初稿

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/latest`

当任务尚无报告初稿时返回 `404`。

### 查询单个报告初稿

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}`

返回指定初稿的 Markdown、章节结构、Claim-Evidence 绑定、基础图表建议、图表解释、图表编辑状态、图表资产下载路径和覆盖率统计。V2-05 后，前端会结合 `/api/v1/report-chart-recipes` 展示模板图表库覆盖状态；V2-06 后，每个已生成图表会带结构化 `interpretation`；V2-07 后，每个图表会返回编辑版本和最后编辑信息。

### 查询报告图表 SVG

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/charts/{chart_id}/svg`

返回 `image/svg+xml`。若图表不存在、资产尚未生成或文件缺失，返回 `404`。

### 查询报告图表数据快照

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/charts/{chart_id}/data`

返回 `application/json`，包含图表标题、类型、绑定证据、数据点、生成器版本和草稿版本。

### 编辑报告图表草稿

- **请求方式 (Method):** `PATCH`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/charts/{chart_id}`
- **Content-Type:** `application/json`

请求体：

```json
{
  "title": "更新后的图表标题",
  "chart_type": "bar",
  "description": "用于管理层复核的图表说明",
  "unit": "%",
  "region": "中国",
  "time_range": "2024",
  "data_points": [
    {
      "evidence_id": "00000000-0000-0000-0000-000000000000",
      "included": true,
      "label": "指标 A",
      "value_text": "99%",
      "numeric_value": 99,
      "unit": "%",
      "region": "中国",
      "time_range": "2024"
    }
  ],
  "interpretation": {
    "summary": "人工复核后的图表解读摘要",
    "key_observations": ["关键观察"],
    "review_notes": ["复核提示"]
  },
  "edit_note": "用于汇报前复核",
  "edited_by": "local-user"
}
```

响应核心字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `updated` | boolean | 是否产生实际变更 |
| `chart` | object | 更新后的单个图表草稿 |
| `draft` | object | 更新后的整份报告初稿 |

编辑成功后会重写图表 SVG、图表 JSON、报告 Markdown，并在 `chart_suggestions[]`、图表 JSON、artifact metadata 和导出 manifest 中保留 `edit_revision`、`last_edited_at`、`last_edited_by` 与 `edit_history`。

### 生成报告初稿

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/generate`
- **Content-Type:** `application/json`

请求体：

```json
{
  "force": false,
  "created_by": "local-user",
  "max_evidence_per_section": 5
}
```

响应核心字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `created` | boolean | 是否创建了新版本；证据未变化且 `force=false` 时复用最新版本 |
| `evidence_count` | number | 参与生成的证据总数 |
| `sections_ready_count` | number | 证据满足最低要求的章节数 |
| `sections_needing_evidence_count` | number | 仍需补证的章节数 |
| `chart_count` | number | 生成的基础图表草稿建议数量 |
| `draft` | object | 报告初稿主体 |

`draft` 关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `draft_id` | uuid | 报告初稿 ID |
| `version` | number | 任务内递增版本号 |
| `title` | string | 报告初稿标题 |
| `status` | string | `draft`、`ready`、`needs_evidence` 或 `failed` |
| `markdown` | string | 可审阅 Markdown 初稿 |
| `sections` | array | 章节结构、摘要、结论和证据绑定 |
| `evidence_ids` | array | 本版本实际使用的证据 ID |
| `chart_suggestions` | array | 基础图表草稿建议、数据点、结构化图表解释、SVG/JSON 资产路径、checksum 和预览 URL |
| `coverage` | object | 章节、结论和证据覆盖统计 |
| `metadata` | object | 生成器版本、证据 fingerprint、报告模板、模板版本、数据截止时间和 Markdown 文件路径 |

### 报告初稿规则

- 生成前要求任务存在且 Shared Workspace 已就绪。
- 生成前要求证据池非空；无证据时返回 `409`，并将草稿池状态标记为 `blocked`。
- 当前实现使用规则生成器，保证本地验收结果稳定。
- 章节模板由任务的 `report_template` 决定；`industry_entry` 保持 V1 的 9 章行业进入结构，`competitive_scan` 和 `policy_impact` 使用各自的章节结构与最低证据要求。
- 图表草稿建议由模板 `chart_recipe_ids` 决定，recipe 元数据集中维护在模板图表库，包含关键指标表、趋势图、玩家对比、产业链关系、竞品评分卡、定位关系图、政策事件矩阵、政策影响路径图和合规缺口清单等。
- V2-06 后，`chart_suggestions[].interpretation` 包含 `summary`、`key_observations`、`review_notes`、`data_profile`、`template_key`、`template_name` 和 `generator_version`。其中 `data_profile` 会记录数据点数量、数值点数量、主题、来源、地区、时间口径、单位和最高/最低数值点等信息。
- V2-07 后，`chart_suggestions[]` 包含 `edit_revision`、`last_edited_at`、`last_edited_by` 和 `edit_history`，用于追踪图表编辑版本。
- `force=false` 时，如果证据 fingerprint 和模板 key 都未变化，复用最新初稿；`force=true` 时创建新版本。
- 生成成功后写入 `report_draft_markdown` artifact，由 `LeadWriter` 负责。
- 生成图表草稿建议后写入 `chart_draft` artifact，由 `CodeWizard` 负责；每个图表同时生成 SVG 资产和 JSON 数据快照。V2-06 后，图表 JSON 和 artifact metadata 均包含同一份 `interpretation`。V2-07 后，图表编辑会重写已有 `chart_draft` artifact，并新增 `chart_suggestion_updated` 操作日志。
- 生成成功后将 `draft_pool_status` 更新为 `active`；有图表建议时将 `chart_pool_status` 更新为 `active`，否则更新为 `blocked`。
- Markdown 文件写入后端 `storage/reports/{task_id}/draft-v{version}.md`，该目录不进入 Git。
- 图表资产写入后端 `storage/charts/{task_id}/draft-v{version}/{chart_id}.svg` 与 `.json`，该目录不进入 Git。

---

## 10A. 交互式证据图谱

### 查询最新初稿证据图谱

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/evidence-map/latest`

返回当前任务最新报告初稿的证据图谱。若任务不存在或尚无报告初稿，返回 `404`。

### 查询指定初稿证据图谱

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/evidence-map`

返回指定报告初稿的图谱投影。图谱只读取既有 ReportDraft、Evidence、Source 和 CitationTrace，不创建新的业务产物。

响应核心字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `task_id` | uuid | 研究任务 ID |
| `draft_id` | uuid | 报告初稿 ID |
| `draft_version` | number | 报告初稿版本 |
| `report_template` | string/null | 报告模板 key |
| `template_name` | string/null | 报告模板名称 |
| `nodes` | array | 图谱节点列表 |
| `edges` | array | 图谱链路列表 |
| `summary` | object | 图谱统计摘要 |

`nodes` 关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `node_id` | string | 前端图谱节点 ID，例如 `claim:summary-C1` |
| `node_type` | string | `section`、`claim`、`evidence`、`source` 或 `gap` |
| `entity_id` | string/null | 对应业务对象 ID；缺口节点可为空或为缺失 Evidence ID |
| `label` | string | 图谱短标签 |
| `title` | string | 节点主标题 |
| `subtitle` | string/null | 节点辅助信息 |
| `status` | string | 节点状态，Claim/Evidence 会聚合溯源状态 |
| `score` | number/null | 置信度或支撑分 |
| `group` | string/null | 分组键，如章节或主题 |
| `metadata` | object | 前端详情面板使用的补充字段 |

`edges` 关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `edge_id` | string | 前端图谱链路 ID |
| `source_node_id` | string | 起点节点 ID |
| `target_node_id` | string | 终点节点 ID |
| `edge_type` | string | `section_claim`、`claim_evidence`、`claim_gap` 或 `evidence_source` |
| `status` | string | `direct_support`、`weak_support`、`missing_evidence`、`source_unavailable`、`untraced` 或来源/章节状态 |
| `label` | string | 链路展示标签，例如 Citation label 或来源层级 |
| `score` | number/null | CitationTrace 支撑分 |
| `metadata` | object | 支撑说明、引用片段、citation_id 等追溯信息 |

`summary` 关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `section_count` | number | 章节节点数 |
| `claim_count` | number | Claim 节点数 |
| `evidence_count` | number | Evidence 节点数 |
| `source_count` | number | Source 节点数 |
| `gap_count` | number | 补证缺口节点数 |
| `node_count` | number | 总节点数 |
| `edge_count` | number | 总链路数 |
| `direct_support_count` | number | 直接支撑 Claim-Evidence 链路数 |
| `weak_support_count` | number | 弱证据链路数 |
| `missing_evidence_count` | number | 缺证链路数 |
| `source_unavailable_count` | number | 来源不可复查链路数 |
| `untraced_edge_count` | number | 尚未运行 CitationTrace 的 Claim-Evidence 链路数 |
| `citation_coverage_percent` | number | 排除缺证和未溯源后的 Claim 覆盖率 |
| `direct_support_percent` | number | 直接支撑 Claim 占比 |

### 证据图谱规则

- 图谱从 ReportDraft 的 `sections[].claims[].evidence_ids` 生成，保证未运行引用溯源前也能展示结构。
- 若当前初稿已有 CitationTrace，Claim-Evidence 链路使用 `support_status`、`support_score`、`support_reason`、`citation_label` 和 `quote_excerpt`。
- 若当前初稿尚无 CitationTrace，已绑定 Evidence 的 Claim-Evidence 链路标记为 `untraced`。
- Claim 未绑定 Evidence 时生成 `gap` 节点和 `missing_evidence` 链路。
- Draft 引用了当前任务不存在的 Evidence 时生成 `gap` 节点和 `source_unavailable` 链路。
- Evidence 会连接到对应 Source；Source 不存在或不可用时，不伪造 Source 节点。
- 图谱查询不写入 artifact、操作日志或 AgentRun，不改变 Shared Workspace 与任务状态。

---

## 11. 引用溯源

### 查询指定初稿引用溯源

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/citations`

按报告内顺序返回指定报告初稿的 CitationTrace 列表。

### 查询最新初稿引用溯源

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/citations/latest`

返回最新报告初稿的引用溯源汇总。若最新初稿尚未生成引用溯源，返回 `404`。

### 生成引用溯源

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/citations/trace`
- **Content-Type:** `application/json`

请求体：

```json
{
  "force": false,
  "created_by": "local-user"
}
```

响应核心字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `created` | boolean | 是否创建了新的引用溯源记录；输入未变化且 `force=false` 时复用 |
| `citation_count` | number | 引用记录数量 |
| `claim_count` | number | Claim 数量 |
| `cited_claim_count` | number | 绑定过 Evidence 的 Claim 数量 |
| `direct_support_count` | number | 直接支撑引用数 |
| `weak_support_count` | number | 弱证据引用数 |
| `missing_evidence_count` | number | 无证据 Claim 数 |
| `source_unavailable_count` | number | 来源不可复查引用数 |
| `citation_coverage_percent` | number | Claim 引用覆盖率 |
| `direct_support_percent` | number | Claim 直接支撑率 |
| `traces` | array | CitationTrace 列表 |

`CitationTrace` 关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `citation_id` | uuid | 引用溯源记录 ID |
| `draft_id` | uuid | 所属报告初稿 ID |
| `evidence_id` | uuid/null | 关联 Evidence ID |
| `source_id` | uuid/null | 关联 Source ID |
| `citation_label` | string | 页面展示引用标签 |
| `section_title` | string | 所属章节标题 |
| `claim_id` | string | Claim ID |
| `claim_text` | string | Claim 文本快照 |
| `support_status` | string | `direct_support`、`weak_support`、`missing_evidence` 或 `source_unavailable` |
| `support_score` | number | 支撑分 |
| `support_reason` | string | 支撑状态解释 |
| `quote_excerpt` | string/null | 引用片段 |
| `source_location` | string/null | 原文位置 |
| `source_name` | string/null | 来源名称 |
| `source_url` | string/null | 来源 URL |
| `source_snapshot` | object | 来源历史快照 |
| `evidence_snapshot` | object | Evidence 历史快照 |

### 引用溯源规则

- 生成前要求任务、报告初稿存在且 Shared Workspace 已就绪。
- Claim 无 Evidence 时生成 `missing_evidence` 记录。
- Evidence 缺失或来源不是 `ready` 时生成 `source_unavailable` 记录。
- Evidence 为 `rejected`、`needs_review`、可信度低于 70，或与 Claim 重合度不足时生成 `weak_support`。
- 其余引用生成 `direct_support`。
- 生成成功后写入 `citation_trace_snapshot` artifact，由 `LeadWriter` 负责。
- 生成成功后写入 `citation_traces_generated` 操作日志。
- 引用溯源不改变任务主状态；F7 质量门禁会消费 CitationTrace 独立生成 ReviewRecord。

---

## 12. 质量门禁

### 查询指定初稿质量门禁记录

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/quality-reviews`

按创建时间倒序返回指定报告初稿的 ReviewRecord 列表。

### 查询最新初稿质量门禁记录

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/quality-reviews/latest`

返回最新报告初稿的最新质量门禁结果。若最新初稿尚未运行质量门禁，返回 `404`。

### 运行质量门禁

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/quality-reviews/run`
- **Content-Type:** `application/json`

请求体：

```json
{
  "force": false,
  "auto_trace": true,
  "created_by": "local-user",
  "min_citation_coverage_percent": 85,
  "min_direct_support_percent": 60,
  "max_weak_support_percent": 30,
  "min_quality_score": 75,
  "allow_missing_evidence": false,
  "allow_source_unavailable": false
}
```

响应核心字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `created` | boolean | 是否创建了新的审核记录；输入未变化且 `force=false` 时复用 |
| `review` | object | ReviewRecord 主体 |

`ReviewRecord` 关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `review_id` | uuid | 质量门禁记录 ID |
| `draft_id` | uuid | 所属报告初稿 ID |
| `status` | string | `passed`、`needs_revision` 或 `blocked` |
| `score` | number | 综合质量评分 |
| `decision_reason` | string | 门禁结论说明 |
| `citation_coverage_percent` | number | Claim 引用覆盖率 |
| `direct_support_percent` | number | Claim 直接支撑率 |
| `weak_support_percent` | number | 弱证据占比 |
| `claim_count` | number | Claim 数量 |
| `citation_count` | number | CitationTrace 数量 |
| `blocker_count` | number | 阻断项数量 |
| `warning_count` | number | 警告项数量 |
| `thresholds` | object | 本次门禁阈值 |
| `checks` | array | 规则检查结果 |
| `findings` | array | Claim、引用或章节级发现 |
| `section_reviews` | array | 章节级审核摘要 |
| `required_actions` | array | 修订动作清单 |

### 质量门禁规则

- 运行前要求任务、报告初稿存在且 Shared Workspace 已就绪。
- `auto_trace=true` 且当前初稿尚无 CitationTrace 时，系统先生成引用溯源。
- `auto_trace=false` 且当前初稿尚无 CitationTrace 时返回 `409`。
- Claim 不存在、引用覆盖率低于阈值、存在无证据 Claim 或来源不可复查引用时产生阻断项。
- 直接支撑率不足、弱证据占比过高或章节仍待补证时产生警告项。
- 有阻断项时状态为 `blocked`；无阻断但有警告或评分不足时状态为 `needs_revision`；全部达标时状态为 `passed`。
- 运行成功后写入 `quality_review_snapshot` artifact，由 `CriticMaster` 负责。
- 运行成功后写入 `quality_review_completed` 操作日志。
- 运行成功后更新审核记录池：通过为 `ready`，需修订为 `active`，阻断为 `blocked`。

---

## 13. 人审修订

### 查询指定初稿人审修订记录

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/human-reviews`

按创建时间倒序返回指定源草稿的人审修订记录。

### 查询最新人审修订结果

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/human-reviews/latest`

返回最近一次人审修订记录和对应结果 ReportDraft。若没有人审修订记录，返回 `404`。

### 应用人审修订

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/human-reviews/apply`
- **Content-Type:** `application/json`

请求体：

```json
{
  "reviewer_id": "local-user",
  "revision_mode": "section_rerun",
  "section_id": "summary",
  "instruction": "删除无证据和来源不可复查断言，保留可复核证据并降低弱证据确定性。",
  "quality_review_id": null,
  "replacement_summary": null,
  "replacement_claims": null,
  "clear_missing_evidence_note": true,
  "created_by": "local-user"
}
```

响应核心字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `source_draft_id` | uuid | 源草稿 ID |
| `result_draft_id` | uuid | 结果草稿 ID |
| `created` | boolean | 是否创建新修订 |
| `revision` | object | HumanReview 主体 |
| `draft` | object | 新生成的 ReportDraft |

`HumanReview` 关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `revision_id` | uuid | 人审修订记录 ID |
| `source_draft_id` | uuid | 源草稿 ID |
| `result_draft_id` | uuid/null | 修订后草稿 ID |
| `quality_review_id` | uuid/null | 关联质量门禁记录 |
| `status` | string | `applied` 或 `rejected` |
| `revision_mode` | string | `section_rerun`、`manual_edit` 或 `mixed` |
| `reviewer_id` | string | 审阅人 |
| `section_id` | string | 修订章节 |
| `instruction` | string | 人审意见 |
| `original_section_snapshot` | object | 修订前章节快照 |
| `revised_section_snapshot` | object | 修订后章节快照 |
| `required_actions_snapshot` | array | F7 required actions 快照 |
| `markdown_patch` | string/null | Markdown diff |
| `change_summary` | string | 修订摘要 |

### 人审修订规则

- 运行前要求任务、报告初稿存在且 Shared Workspace 已就绪。
- 未指定 `quality_review_id` 时，系统使用源草稿最近一次质量门禁记录；没有质量门禁记录时也允许人工修订。
- `section_rerun` 会消费门禁 findings，删除无证据或来源不可复查 Claim，并降级弱证据 Claim。
- `manual_edit` 和 `mixed` 可提交替换摘要与替换 Claim。
- 修订成功后创建新的 ReportDraft 版本，不修改源草稿。
- 修订成功后写入 `report_draft_markdown` 和 `human_review_revision` artifact。
- 修订成功后写入 `human_review_revision_applied` 操作日志。
- 修订成功后将草稿池和审核记录池置为 `active`，新稿需要重新运行引用溯源和质量门禁。

---

## 10B. 完整知识图谱

### 查询任务最新知识图谱

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/knowledge-graph/latest`

返回当前任务最新报告初稿对应的完整知识图谱。图谱包含任务上下文、草稿、章节、Claim、Evidence、Source、Chart、实体、关系和补证缺口。

### 查询指定草稿知识图谱

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/knowledge-graph`

该接口只读生成当前草稿的图谱投影，不会创建持久化图谱记录。

### 重建并持久化指定草稿知识图谱

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/knowledge-graph/rebuild`
- **Content-Type:** `application/json`

请求体：

```json
{
  "force": false,
  "created_by": "local-user"
}
```

响应返回 `created` 和 `graph`。`force=false` 且图谱指纹未变化时复用现有快照；历史快照缺少数据库持久化记录时，会自动补写节点和关系。

知识图谱响应核心字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `graph_id` | uuid/null | 持久化图谱 ID；只读投影尚未持久化时为空 |
| `graph_version` | string | 图谱版本，例如 `knowledge_graph_triples_v1` |
| `graph_fingerprint` | string | 当前任务和草稿内容的稳定指纹 |
| `enrichment_mode` | string | 当前实体和关系增强模式 |
| `nodes` | array | 上下文、草稿、章节、Claim、Evidence、Source、Chart、实体和缺口节点 |
| `edges` | array | 支撑、溯源、实体提及、图表关联和上下文关系 |
| `triples` | array | 由关系映射而成的三元组列表，包含 subject / predicate / object、状态、证据 ID、来源 ID、溯源和元数据 |
| `summary` | object | 节点、关系、风险、覆盖率和节点类型统计 |

## 14. 版本导出

### 查询指定草稿版本导出记录

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/exports`

按创建时间倒序返回指定报告草稿的 ExportRecord 列表。

### 查询任务最新版本导出

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/exports/latest`

返回当前任务最近一次版本导出结果。若尚未创建导出包，返回 `404`。

### 创建版本导出包

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/drafts/{draft_id}/exports`
- **Content-Type:** `application/json`

请求体：

```json
{
  "created_by": "local-user",
  "export_format": "docx_zip",
  "require_quality_passed": true,
  "include_citations": true,
  "include_quality_review": true,
  "include_human_review": true,
  "include_evidence": true,
  "include_sources": true,
  "include_evidence_map": true,
  "include_knowledge_graph": true
}
```

响应核心字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `created` | boolean | 是否创建了新的导出记录 |
| `export` | object | ExportRecord 主体 |

`ExportRecord` 关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `export_id` | uuid | 版本导出记录 ID |
| `draft_id` | uuid | 被导出的报告草稿 ID |
| `quality_review_id` | uuid/null | 绑定的最新质量门禁记录 |
| `human_review_id` | uuid/null | 绑定的人审修订记录 |
| `status` | string | `ready` 或 `failed` |
| `export_format` | string | `markdown_zip` / `docx_zip` / `pdf_zip` / `pptx_zip` |
| `package_path` | string/null | 后端本地 ZIP 文件路径 |
| `package_size_bytes` | number | ZIP 文件大小 |
| `package_checksum` | string/null | ZIP 文件 SHA256 |
| `manifest` | object | 导出清单和追溯摘要 |
| `included_artifacts` | array | ZIP 内文件清单 |
| `download_url` | string/null | 下载接口路径 |

### 下载版本导出包

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/exports/{export_id}/download`

返回 `application/zip` 文件。若导出记录或 ZIP 文件不存在，返回 `404`。

### 版本导出规则

- 创建导出前要求任务、报告草稿存在且 Shared Workspace 已就绪。
- 默认 `require_quality_passed=true`，正式导出必须绑定当前草稿最新且状态为 `passed` 的质量门禁记录。
- 允许 `require_quality_passed=false` 创建非正式草稿包，但 manifest 会标记 `formal_export=false`。
- `export_format=markdown_zip` 时，ZIP 固定包含 `report.md`、`manifest.json`、`draft.json` 和 `task.json`。
- `export_format=docx_zip` 时，ZIP 固定包含 `report.docx`、`report.md`、`manifest.json`、`draft.json` 和 `task.json`；其中 `report.docx` 为合法 Office Open XML 文档。
- `export_format=pdf_zip` 时，ZIP 固定包含 `report.pdf`、`report.md`、`manifest.json`、`draft.json` 和 `task.json`；其中 `report.pdf` 为后端生成的合法 PDF 字节流。
- `export_format=pptx_zip` 时，ZIP 固定包含 `report.pptx`、`report.md`、`manifest.json`、`draft.json` 和 `task.json`；其中 `report.pptx` 为合法 Office Open XML 演示文稿。
- 若报告草稿已生成图表资产，ZIP 还会包含 `charts/{chart_id}.svg` 和 `charts/{chart_id}.json`。
- 勾选对应选项后，ZIP 还会包含 `citations.json`、`quality-review.json`、`human-review.json`、`evidence.json`、`sources.json`、`evidence-map.json`、`evidence-map.svg`、`knowledge-graph.json` 和 `knowledge-graph.svg`。
- `include_evidence_map` 默认 `true`；`evidence-map.json` 为 V2-03 图谱投影快照，`evidence-map.svg` 为可离线查看的静态图谱。
- `include_knowledge_graph` 默认 `true`；`knowledge-graph.json` 为完整知识图谱快照，`knowledge-graph.svg` 为可离线查看的静态图谱。关闭后不写入这两个文件，manifest 中 `knowledge_graph.included=false`，对应 provenance 计数为 0。
- `manifest.provenance_counts` 会记录证据图谱节点数和链路数；`manifest.evidence_map` 会记录图谱是否纳入、节点数、链路数、引用覆盖率和直接支撑率。
- V2-06 后，`manifest.provenance_counts.chart_interpretation_count` 会记录纳入解释摘要的图表数量，`manifest.chart_interpretations` 会列出每个图表的 `chart_id`、标题、类型、解释摘要、观察数量、复核提示数量和解释生成器版本。V2-07 后，`chart_interpretations[]` 同时包含 `edit_revision`、`last_edited_at` 和 `last_edited_by`。
- `manifest.deliverables` 会声明主交付文件；`included_artifacts` 中主交付物的 `kind` 分别为 `report_markdown`、`report_docx`、`report_pdf` 或 `report_pptx`，图表文件的 `kind` 为 `chart_svg` 或 `chart_data`，证据图谱文件的 `kind` 为 `evidence_map_snapshot` 或 `evidence_map_svg`，完整知识图谱文件的 `kind` 为 `knowledge_graph_snapshot` 或 `knowledge_graph_svg`。
- 创建成功后写入 `version_export_package` artifact 和 `version_export_created` 操作日志。
- ZIP 文件写入后端 `storage/exports/{task_id}/`，`markdown_zip` 文件名为 `report-v{version}-{export_id}.zip`，`docx_zip` 文件名为 `report-v{version}-docx-{export_id}.zip`，`pdf_zip` 文件名为 `report-v{version}-pdf-{export_id}.zip`，`pptx_zip` 文件名为 `report-v{version}-pptx-{export_id}.zip`，该目录不进入 Git。

---

## 15. 博查资料发现

### 查询资料发现运行记录

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/sources/discovery-runs`

按创建时间倒序返回指定任务的 `SourceDiscoveryRun` 列表。

### 查询资料发现候选来源

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/sources/discovery-candidates`

按创建时间倒序返回指定任务的 `SourceDiscoveryCandidate` 列表。

### 查询模板感知资料发现建议

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/sources/discovery-suggestions`

按任务的 `report_template` 返回资料发现建议上下文。该接口只依赖任务存在，不要求 Shared Workspace 已 ready；真正调用博查发现仍要求研究计划已确认且工作区就绪。

响应字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `task_id` | uuid | 任务 ID |
| `report_template` | string | 模板 key：`industry_entry` / `competitive_scan` / `policy_impact` |
| `template_name` | string | 模板中文名 |
| `template_version` | string | 模板版本 |
| `suggested_query` | string | 后端基于行业、地区、时间范围和模板主题生成的建议搜索词 |
| `query_examples` | array | 可复用的搜索词示例 |
| `recommended_subjects` | array | 模板建议证据主题 |
| `template_terms` | array | 模板主题扩展词 |
| `source_priorities` | array | 当前模板优先关注的来源类型 |
| `boost_domains` | array | 模板感知可信域名 boost 列表 |
| `boost_queries` | array | 使用建议搜索词生成的 boost 查询 |
| `search_focus` | string | 模板搜索重点摘要 |

### 调用博查发现候选来源

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/sources/discover`
- **Content-Type:** `application/json`

请求体：

```json
{
  "query": "新能源汽车 2025 市场规模 政策 竞争格局",
  "freshness": "oneYear",
  "count": 10,
  "summary": true,
  "created_by": "local-user"
}
```

响应体：

| 字段 | 类型 | 说明 |
|---|---|---|
| `task_id` | uuid | 任务 ID |
| `run` | object | 本次资料发现运行记录 |
| `candidates` | array | 候选来源列表 |

候选来源关键字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `candidate_id` | uuid | 候选来源 ID |
| `status` | string | `candidate` / `imported` / `duplicate` / `blocked` / `failed` / `skipped` |
| `title` | string | 搜索结果标题 |
| `url` | string | 原始 URL |
| `normalized_url` | string | 规范化 URL |
| `site_name` | string/null | 站点名称 |
| `snippet` | string/null | 搜索片段 |
| `summary` | string/null | 博查摘要 |
| `score` | number | 候选评分 |
| `source_tier_hint` | string | 系统推断的来源层级 |
| `license_status_hint` | string | 系统推断的授权状态 |
| `import_error` | string/null | 拦截或导入失败原因 |
| `metadata.quality` | object | F11/F12 候选质量画像、排序信号、原始排名、推荐/降权理由和导入策略 |

`metadata.quality` 常用字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `profile` | string | 来源画像，例如 `official` / `industry_association` / `trusted_publisher` / `general_web` |
| `label` | string | 中文质量标签 |
| `import_policy` | string | F12 导入策略：`recommended` / `manual_review` / `not_importable` |
| `default_selected` | boolean | 前端是否默认勾选；推荐来源为 `true`，需人工确认和不可导入来源为 `false` |
| `signals` | array | 加分信号 |
| `penalties` | array | 降权或拦截原因 |
| `recommendation` | string | 中文推荐或处理说明 |
| `template` | object/null | V2-02 模板上下文，包含模板 key、名称、版本、建议主题和候选命中主题 |
| `template_relevance_score` | number | 模板相关性加分 |
| `matched_template_subjects` | array | 候选命中的模板主题 |
| `matched_template_terms` | array | 候选命中的模板扩展词 |
| `original_rank` | number | 博查原始排名 |
| `reranked_rank` | number | F11 重排后排名 |

### 导入候选来源

- **请求方式 (Method):** `POST`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/sources/import-discovered`
- **Content-Type:** `application/json`

请求体：

```json
{
  "created_by": "local-user",
  "candidates": [
    {
      "candidate_id": "550e8400-e29b-41d4-a716-446655440000",
      "source_type": "url",
      "license_status": "public",
      "tier": "tier_2",
      "quality_confirmed": false
    }
  ]
}
```

导入会复用 F3 URL 接入链路。博查摘要只作为来源线索，不直接写入 Evidence。

资料发现规则：

- 研究计划必须已确认，且 Shared Workspace 必须 ready。
- 后端通过 `POST {BOCHA_BASE_URL}/web-search` 调用博查，并使用 `Authorization: Bearer {BOCHA_API_KEY}`。
- 发现成功会写入 `source_discovery_snapshot` artifact 和 `source_discovery_completed` 操作日志。
- 缺少 `BOCHA_API_KEY`、博查请求失败或返回格式异常时，接口返回中文错误，并记录 `failed` 状态的 SourceDiscoveryRun 和 `source_discovery_failed` 操作日志。
- 候选 URL 会先执行规范化、任务内去重、来源池重复检测和公开 URL 拦截。
- blocked 候选不能导入；F11 标记为 skipped 的低质候选也不能导入；imported 候选再次导入只计入 `duplicate_count`，保留原 `source_id`。
- F11/V2-02 会使用主查询加模板感知可信域名定向召回，并基于官方/监管/协会/交易所域名、白名单命中、站点可信关键词、搜索词匹配度、模板主题匹配度和低质域名惩罚重排候选；候选 `rank` 为重排后排名，`metadata.quality.original_rank` 保留博查原始排名。
- V2-02 会将 `report_template`、`template_name`、`recommended_subjects`、`boost_domains`、`boost_queries` 和 `search_focus` 写入发现运行 metadata、发现快照 artifact、操作日志和 AgentRun 摘要。
- F12 会根据 `metadata.quality.import_policy` 控制导入：`recommended` 可直接导入，`manual_review` 必须提交 `quality_confirmed=true`，`not_importable` 不导入。
- 前端默认只勾选 `metadata.quality.default_selected=true` 的推荐候选；一般公开网页会展示为“需人工确认”，用户手动勾选后才提交确认标记。
- 博查摘要、snippet 和搜索总结只作为来源线索，不直接写入 Evidence。

## 16. Agent 运行轨迹

### 查询任务 Agent 运行轨迹

- **请求方式 (Method):** `GET`
- **请求路径 (Path):** `/api/v1/research-tasks/{task_id}/agent-runs`

按创建时间升序返回当前任务的 AgentRun 列表。任务不存在时返回 `404`。

响应字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `run_id` | uuid | Agent 运行记录 ID |
| `task_id` | uuid | 所属研究任务 ID |
| `agent_id` | string | Agent ID，例如 `ChiefArchitect`、`DeepScout`、`DataAnalyst`、`LeadWriter`、`CodeWizard`、`CriticMaster` |
| `input_summary` | object | 输入摘要 |
| `output_summary` | object | 输出摘要 |
| `status` | string | `pending`、`running`、`succeeded`、`failed` 或 `cancelled` |
| `failure_reason` | string/null | 失败原因 |
| `handoff_to` | string/null | 交接对象 |
| `created_at` | datetime | 创建时间 |
| `updated_at` | datetime | 更新时间 |

响应示例：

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

### Agent 运行轨迹规则

- 生成研究计划时写入 `ChiefArchitect`。
- 博查资料发现、候选导入、URL/文件接入写入 `DeepScout`。
- 证据抽取写入 `DataAnalyst`。
- 报告初稿、引用溯源和版本导出写入 `LeadWriter`。
- 图表草稿建议写入 `CodeWizard`。
- 质量门禁写入 `CriticMaster`。
- AgentRun 摘要只保存计数、状态、ID、格式、版本、模型名和门禁结果等安全字段。
- AgentRun 摘要不得保存 API Key、token、secret、authorization、来源正文、证据正文、报告正文、完整 prompt 或完整模型响应。

## 17. 错误码

| 错误码 | 场景 | 处理建议 |
|---|---|---|
| `TASK_REQUIRED_FIELD_MISSING` | 任务必填字段缺失 | 补充字段后重新提交 |
| `TASK_NOT_FOUND` | 任务不存在 | 检查 `task_id` |
| `WORKSPACE_INIT_FAILED` | 工作区初始化失败 | 查看 `failure_reason` 后重试 |
| `PLAN_INPUT_INSUFFICIENT` | 计划输入不足 | 补充研究目标或范围 |
| `PLAN_NOT_CONFIRMED` | 计划未确认 | 先确认、修改或终止计划 |
| `INVALID_CONFIRMATION_ACTION` | 确认动作非法 | 使用 `confirm`、`modify` 或 `terminate` |
| `SOURCE_NOT_READY` | 暂无可用来源 | 先接入或修复来源 |
| `EVIDENCE_EXTRACTION_FAILED` | 证据抽取失败 | 检查来源解析结果后重试 |
| `DRAFT_EVIDENCE_EMPTY` | 证据池为空，无法生成报告初稿 | 先接入资料并抽取证据 |
| `DRAFT_NOT_FOUND` | 报告初稿不存在 | 先生成初稿或检查 `draft_id` |
| `EVIDENCE_MAP_NOT_FOUND` | 证据图谱无法生成 | 先生成报告初稿或检查 `draft_id` |
| `CITATION_TRACE_NOT_FOUND` | 引用溯源不存在 | 先生成引用溯源或检查 `draft_id` |
| `QUALITY_REVIEW_NOT_FOUND` | 质量门禁记录不存在 | 先运行质量门禁或检查 `draft_id` |
| `QUALITY_REVIEW_INPUT_MISSING` | 未生成引用溯源且不允许自动补全 | 先生成引用溯源或开启 `auto_trace` |
| `HUMAN_REVIEW_NOT_FOUND` | 人审修订记录不存在 | 先提交人审修订或检查 `draft_id` |
| `HUMAN_REVIEW_SECTION_NOT_FOUND` | 修订章节不存在 | 检查 `section_id` |
| `EXPORT_NOT_FOUND` | 版本导出记录不存在 | 先创建导出包或检查 `export_id` |
| `EXPORT_QUALITY_GATE_REQUIRED` | 正式导出前缺少通过的质量门禁 | 先运行质量门禁并处理阻断项 |
| `SOURCE_DISCOVERY_CONFIG_MISSING` | 缺少博查 API Key | 配置 `BOCHA_API_KEY` 后重试 |
| `SOURCE_DISCOVERY_FAILED` | 博查请求失败或返回格式异常 | 稍后重试，或检查博查服务与后端日志 |
| `SOURCE_DISCOVERY_CANDIDATE_BLOCKED` | 候选 URL 不符合公开接入规则 | 更换来源或改用授权文件上传 |
| `AGENT_RUN_TASK_NOT_FOUND` | 查询 Agent 运行轨迹时任务不存在 | 检查 `task_id` |

---

## 18. 状态流转约束

```text
created → planning → waiting_confirmation → ready_for_ingestion → ingesting
```

失败状态包括：

- `workspace_init_failed`
- `needs_human_clarification`
- `blocked_by_missing_input`
- `cancelled`

计划确认后允许进入博查资料发现或资料接入；来源接入成功后任务进入 `ingesting`。资料发现、证据抽取、报告初稿生成、引用溯源、质量门禁、人审修订、版本导出和 AgentRun 写入不单独推进任务状态，但会更新 Shared Workspace 产物、操作日志和相关产物记录。
