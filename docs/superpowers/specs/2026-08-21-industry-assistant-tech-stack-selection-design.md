# 行业信息助手第一阶段技术选型设计

> 日期：2026-08-21  
> 范围：V1 第一阶段实现前准备、技术栈、项目骨架、前端策略、实现顺序  
> 状态：待用户审查

---

## 1. 设计目标

本设计用于固化「行业信息助手」V1 第一阶段的技术选型和实现前准备结论。

第一阶段只覆盖以下闭环：

```text
创建研究任务
  → 初始化 Shared Workspace
  → 生成研究计划
  → 用户确认、修改或终止
  → 操作留痕与状态验证
```

本设计不进入代码实现，不包含完整资料接入、报告生成、图表分析、质量门禁、导出、权限后台等后续能力。

---

## 2. 技术选型结论

采用「生产级技术基线 + 分阶段启用复杂组件」策略。

### 2.1 后端技术基线

| 能力 | 技术 | 第一阶段策略 |
|---|---|---|
| API 服务 | FastAPI | 直接启用 |
| 主数据库 | PostgreSQL | 直接启用 |
| ORM | SQLAlchemy | 直接启用 |
| 数据库迁移 | Alembic | 直接启用 |
| 后台任务 | Celery + Redis | 架构确定，分阶段启用 |
| 测试 | pytest | 直接启用 |

### 2.2 前端技术基线

| 能力 | 技术 | 第一阶段策略 |
|---|---|---|
| Web 框架 | Next.js | 直接纳入骨架 |
| UI 框架 | React | 直接纳入骨架 |
| 类型系统 | TypeScript | 直接纳入骨架 |
| 样式 | Tailwind CSS | 直接纳入骨架 |
| 组件库 | shadcn/ui | 直接纳入骨架 |
| 设计到代码 | Figma 方案 B | 生成组件和页面初稿，业务逻辑手写 |

---

## 3. 选型理由

### 3.1 为什么选择 FastAPI

`FastAPI` 适合构建 AI Agent 类产品的后端服务。它天然适合接口化、异步调用、类型约束和服务拆分，后续接入多 Agent 编排、资料处理、RAG、LangGraph 或 MCP 时更自然。

### 3.2 为什么选择 PostgreSQL

`PostgreSQL` 作为第一阶段正式数据底座，避免先用 SQLite 再迁移带来的字段类型、JSON 存储、并发行为和迁移脚本差异。任务、工作区、研究计划、Agent 运行记录、操作日志和后续证据库都应落在同一个长期可扩展的数据底座上。

### 3.3 为什么选择 SQLAlchemy 和 Alembic

`SQLAlchemy` 用于统一数据库模型和业务代码之间的映射，减少手写 SQL 的分散风险。`Alembic` 用于记录数据库结构变更，保证后续字段扩展、表结构调整和多人协作时有明确迁移路径。

### 3.4 为什么选择 Celery + Redis

`Celery` 是 Python 生态成熟的后台任务系统，适合承接耗时任务、失败重试、任务状态追踪和多 Worker 扩展。`Redis` 作为任务消息中间件，用于承载任务投递和消费。

第一阶段不强制所有任务都通过 Celery 执行，而是通过 `TaskRunner` 抽象支持同步执行和 Celery 执行两种模式。这样可以先降低本地开发复杂度，同时为后续多 Agent、资料解析、报告生成和质量检查预留长期架构。

### 3.5 为什么选择 Next.js + shadcn/ui

本产品前端是研究工作台，不是单纯表单工具。后续需要承载任务创建、状态追踪、计划确认、Agent 运行记录、证据查看和报告审阅等页面。`Next.js + React + TypeScript + Tailwind CSS + shadcn/ui` 适合构建组件化、可维护、企业级风格的 Web 工作台，也适合从 Figma 设计稿转成可维护前端。

---

## 4. 分阶段启用策略

本项目采用「地基按生产标准打，第一层先跑通闭环」的策略。

```text
PostgreSQL / FastAPI / 目录分层 = 生产级地基
F0 / F1 / F2 闭环 = 第一层可运行能力
Celery + Redis = 后台任务系统
TaskRunner = 同步/异步切换层
```

### 4.1 第一阶段直接启用

- FastAPI API 服务。
- PostgreSQL 数据库。
- SQLAlchemy 数据模型。
- Alembic 迁移。
- pytest 自动测试。
- Next.js 前端骨架。
- 最小前端页面。

### 4.2 第一阶段预留但不过度实现

- Celery Worker 的完整生产部署。
- Redis 任务队列的复杂编排。
- 多 Agent 并发调度。
- 定时任务。
- 长链路任务追踪面板。

### 4.3 TaskRunner 规则

业务代码不直接依赖 Celery，而是调用 `TaskRunner`。

```text
开发 / 第一阶段简单模式：TaskRunner 同步执行任务
生产 / 扩展模式：TaskRunner 投递到 Celery 后台执行
```

业务状态以数据库为准，Celery 只负责执行任务，不作为业务状态的唯一来源。

---

## 5. 项目骨架设计

建议采用前后端分离结构。

```text
my-project/
  backend/
    app/
      main.py
      core/
        config.py
        logging.py
      db/
        session.py
        base.py
      api/
        v1/
          research_tasks.py
          shared_workspaces.py
          research_plans.py
      schemas/
        research_task.py
        shared_workspace.py
        research_plan.py
      models/
        research_task.py
        shared_workspace.py
        research_plan.py
        agent_run.py
        operation_log.py
      repositories/
        research_task_repository.py
        workspace_repository.py
        plan_repository.py
        log_repository.py
      services/
        research_task_service.py
        workspace_service.py
        planning_service.py
      agents/
        chief_architect.py
        contracts.py
      workers/
        task_runner.py
        celery_app.py
        planning_tasks.py
    alembic/
    tests/

  frontend/
    app/
      research-tasks/
        new/
        [taskId]/
      research-plans/
        [planId]/
        confirm/
    components/
      research-task-form/
      task-status-card/
      shared-workspace-summary/
      research-plan-viewer/
      plan-confirmation-actions/
    lib/
      api-client.ts
      types.ts

  specs/
  docs/
  scripts/
```

### 5.1 后端分层原则

- `api/` 只负责接口入口和请求响应组织。
- `schemas/` 只负责请求和响应数据结构。
- `models/` 只负责数据库模型。
- `repositories/` 只负责数据库读写。
- `services/` 只负责业务流程。
- `agents/` 只负责 Agent 契约和运行封装。
- `workers/` 只负责后台任务入口和执行方式切换。
- `tests/` 验证接口、服务、状态流转和错误处理。

### 5.2 前端分层原则

- `app/` 放页面路由。
- `components/` 放可复用业务组件。
- `lib/api-client.ts` 统一封装对 FastAPI 的调用。
- `lib/types.ts` 统一前端类型定义。
- Figma 生成代码进入前端后必须整理成组件结构，不能直接作为最终业务代码。

---

## 6. 第一阶段前端范围

第一阶段前端只做最小可用界面，覆盖 3 个页面。

### 6.1 创建研究任务页

用于填写行业研究任务，字段包括：

- 行业名称。
- 研究地区。
- 时间范围。
- 研究目的。
- 目标读者。
- 排除范围。

页面需要展示第一阶段流程说明：

```text
创建任务 → 初始化工作区 → 生成研究计划 → 用户确认
```

### 6.2 任务详情页

用于展示任务基础信息和当前状态，内容包括：

- `task_id`
- `workspace_id`
- 行业名称。
- 研究地区。
- 时间范围。
- 研究目的。
- 目标读者。
- 排除范围。
- 当前状态。
- Shared Workspace 初始化摘要。

### 6.3 研究计划确认页

用于展示 `ChiefArchitect` 生成的研究计划，并允许用户执行：

- 确认计划。
- 提交修改意见。
- 终止任务。

未确认研究计划前，不允许进入资料接入阶段。

---

## 7. Figma 到前端代码策略

采用 Figma 方案 B：生成组件 + 页面初稿，业务逻辑手写。

### 7.1 Figma 适合生成

- 页面布局。
- 静态组件。
- 表单视觉样式。
- 卡片、按钮、状态标签、步骤条。
- Mock 数据页面。

### 7.2 人工实现或重构

- API 调用。
- 表单校验。
- 状态流转。
- 错误处理。
- 加载态。
- 业务组件拆分。
- 测试。

### 7.3 质量要求

Figma 生成代码不能直接作为最终代码。进入项目后必须整理为 `Next.js + React + TypeScript + Tailwind CSS + shadcn/ui` 的可维护结构。

---

## 8. 第一阶段实现顺序

已确认第一阶段先后端闭环，再接最小前端。

```text
1. 后端基础设施
   FastAPI 项目、配置、PostgreSQL 连接、Alembic、pytest

2. 核心数据模型
   research_tasks、shared_workspaces、research_plans、plan_confirmations、agent_runs、operation_logs

3. Shared Workspace 初始化
   创建任务时同步初始化工作区

4. 研究任务创建与查询
   POST /research-tasks
   GET /research-tasks/{task_id}

5. TaskRunner 与 ChiefArchitect 占位
   先支持同步执行，结构上预留 Celery

6. 研究计划生成
   POST /research-tasks/{task_id}/plans

7. 研究计划确认
   POST /research-plans/{plan_id}/confirmations

8. 操作留痕与状态验证
   所有关键动作写入 operation_logs

9. 最小前端页面接入
   创建任务页、任务详情页、计划确认页
```

---

## 9. 不纳入第一阶段的内容

以下内容不纳入第一阶段实现：

- 资料接入。
- 联网采集。
- 证据抽取。
- 完整报告生成。
- 图表生成。
- 质量门禁主流程。
- 人审章节重跑。
- Markdown / DOCX / PDF 导出。
- 完整权限后台。
- 多 Agent 并发编排。

这些能力只通过字段、状态、目录和接口边界预留。

---

## 10. 验证策略

第一阶段验证重点是闭环是否可靠，不验证完整报告质量。

必须验证：

- 必填字段校验有效。
- 创建研究任务后能初始化 Shared Workspace。
- 任务状态能正确流转。
- 研究计划能生成或返回明确失败状态。
- 用户能确认、修改或终止研究计划。
- 未确认计划前不能进入资料接入。
- 关键动作写入 `operation_logs`。
- 后端核心接口有 pytest 覆盖。
- 最小前端页面能调用后端接口并展示状态。

---

## 11. 规格自检

- 没有未决占位符。
- 技术选型与用户确认结论一致。
- 第一阶段范围只覆盖 `F0 / F1 / F2`。
- `Celery + Redis` 已明确为确定架构，但通过 `TaskRunner` 分阶段启用。
- 前端已纳入骨架，但第一阶段只做最小可用界面。
- Figma 自动生成边界已明确，不直接生成最终业务逻辑。
- 实现顺序已按后端闭环优先、前端最小接入收敛。

---

## 12. 下一步

请用户审查本设计。确认后，再进入实现计划编写阶段，不直接写代码。
