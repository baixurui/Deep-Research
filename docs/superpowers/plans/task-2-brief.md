# 任务 2 简报：建立领域模型、枚举与数据库迁移

工作目录：`D:\myproject\产品调研\my-project`。

## 任务目标

为行业信息助手 V1 第一阶段 `F0 / F1 / F2` 建立 SQLAlchemy 领域模型、统一枚举、Pydantic schema 和 Alembic 初始迁移。

## 必须创建

- `backend/app/models/enums.py`
- `backend/app/models/research_task.py`
- `backend/app/models/shared_workspace.py`
- `backend/app/models/research_plan.py`
- `backend/app/models/plan_confirmation.py`
- `backend/app/models/agent_run.py`
- `backend/app/models/workspace_artifact.py`
- `backend/app/models/operation_log.py`
- `backend/app/schemas/common.py`
- `backend/app/schemas/research_task.py`
- `backend/app/schemas/shared_workspace.py`
- `backend/app/schemas/research_plan.py`
- `backend/alembic.ini`
- `backend/alembic/env.py`
- `backend/alembic/versions/0001_initial.py`
- `backend/tests/db/test_models.py`

## 已有基础设施

任务 1 已创建：
- `backend/app/core/config.py`
- `backend/app/db/base.py`
- `backend/app/db/session.py`
- FastAPI 健康检查。

请先读取现有文件，沿用其风格；不要重写任务 1。

## 数据对象

必须覆盖：

- `research_tasks`
- `shared_workspaces`
- `research_plans`
- `plan_confirmations`
- `agent_runs`
- `workspace_artifacts`
- `operation_logs`

所有对象必须能追溯到 `task_id`；计划追溯到 `plan_id`；工作区产物追溯到 `workspace_id`。

## 核心状态

主任务状态至少包括：

- `created`
- `planning`
- `waiting_confirmation`
- `ready_for_ingestion`
- `workspace_init_failed`
- `needs_human_clarification`
- `blocked_by_missing_input`
- `cancelled`

注意：现有技术文档中 API 示例使用过 `ready_for_ingestion`，任务状态机也使用过 `waiting_confirmation`；模型枚举应以这些业务状态为准，不要自行改成前端中文。

计划确认动作：`confirm`、`modify`、`terminate`。

## 数据模型最低要求

- `research_tasks`：任务 ID、6 个任务输入字段、状态、创建人、创建时间、更新时间。
- `shared_workspaces`：工作区 ID、task_id、5 个池状态、初始化状态、失败原因、时间字段。
- `research_plans`：计划 ID、task_id、假设、报告大纲、Agent 分工、阶段编排、计划状态、handoff_to、时间字段。
- `plan_confirmations`：确认 ID、task_id、plan_id、动作、意见、操作人、时间字段。
- `agent_runs`：运行 ID、task_id、agent_id、输入摘要、输出摘要、状态、失败原因、handoff_to、时间字段。
- `workspace_artifacts`：产物 ID、workspace_id、task_id、产物类型、责任 Agent、状态、时间字段。
- `operation_logs`：日志 ID、task_id、actor_id、action、target_type、target_id、时间字段。

对列表、假设、JSON 结构等不适合强关系建模的字段，使用 PostgreSQL JSONB，并设置合理默认值。

## 关系要求

- `research_tasks` 1:1 `shared_workspaces`
- `research_tasks` 1:N `research_plans`
- `research_plans` 1:N `plan_confirmations`
- `research_tasks` 1:N `agent_runs`
- `shared_workspaces` 1:N `workspace_artifacts`
- `research_tasks` 1:N `operation_logs`

## TDD 要求

先写失败测试，至少覆盖：

1. 任务默认状态为 `created`。
2. 任务可以关联一个工作区。
3. 计划可以保存 5 个假设并关联任务。
4. 计划确认动作只接受 `confirm`、`modify`、`terminate`。
5. 模型表之间的关键外键关系可建立。

测试命令：`cd backend && python -m pytest tests/db/test_models.py -q`。

Alembic 迁移至少应能生成上述 7 张表；如果本机没有 PostgreSQL，确保迁移脚本语法和 metadata 配置正确，并在报告中如实说明未运行的命令。不要用 SQLite 替代正式模型中的 PostgreSQL JSONB。

## 范围限制

不要实现 repositories、services、API、TaskRunner、Celery 或前端；这些属于后续任务。
不要 commit。

## 报告

完成后写：`docs/superpowers/plans/task-2-report.md`。
报告只包含：状态、变更文件、测试命令、测试结果、疑虑。完成后返回 `DONE` 或 `DONE_WITH_CONCERNS` 及报告路径。