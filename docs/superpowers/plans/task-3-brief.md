# 任务 3 简报：实现任务创建、工作区初始化与只读查询 API

工作目录：`D:\myproject\产品调研\my-project`。

## 任务目标

实现第一阶段的任务创建、工作区初始化、任务查询、工作区查询接口，并让它们基于任务 2 已完成的领域模型工作。

## 必做范围

- `POST /api/v1/research-tasks`
- `GET /api/v1/research-tasks/{task_id}`
- `GET /api/v1/shared-workspaces/{workspace_id}`
- 任务创建时同步初始化 Shared Workspace
- 任务创建后状态进入 `planning`
- 返回 `task_id`、`workspace_id`、状态和必要的说明

## 已有基础

任务 1 和任务 2 已完成：
- `backend/app/main.py`
- `backend/app/core/config.py`
- `backend/app/core/logging.py`
- `backend/app/db/base.py`
- `backend/app/db/session.py`
- `backend/app/models/*`
- `backend/app/schemas/*`
- `backend/alembic/*`
- `backend/tests/db/test_models.py`

请先读这些已有文件，沿用风格，不重写任务 1 和任务 2。

## 需要实现

- 后端仓储层：`backend/app/repositories/base.py`、`research_task_repository.py`、`workspace_repository.py`
- 后端服务层：`backend/app/services/research_task_service.py`、`workspace_service.py`
- API 层：`backend/app/api/v1/research_tasks.py`、`backend/app/api/v1/shared_workspaces.py`
- 测试：`backend/tests/api/test_research_tasks.py`

## API 语义

### 创建任务

请求字段：
- `industry_name`
- `region`
- `time_range`
- `research_goal`
- `target_audience`
- `exclusion_scope`
- `created_by`

返回至少包含：
- `task_id`
- `workspace_id`
- `status = planning`

### 查询任务

返回至少包含：
- `task_id`
- `workspace_id`
- 6 个输入字段
- `status`

### 查询工作区

返回至少包含：
- `workspace_id`
- `task_id`
- 5 个池状态
- `init_status`
- `failure_reason`

## 业务约束

- 创建任务必须自动初始化 Shared Workspace。
- 未确认计划前不进入资料接入。
- 这里只做任务与工作区相关 API，不做计划生成、不做确认、不做终止。
- 遵守第一阶段 `F0 / F1 / F2` 范围。

## TDD 要求

先写失败测试，至少覆盖：
1. 创建任务成功后返回 `task_id` 与 `workspace_id`。
2. 创建任务后状态进入 `planning`。
3. 查询任务能返回工作区 ID 和基础字段。
4. 查询工作区能返回 5 个池状态。
5. 缺少必填字段时返回明确校验失败。

测试命令：
- `cd backend && python -m pytest tests/api/test_research_tasks.py -q`

## 范围限制

- 不实现计划生成。
- 不实现确认、修改、终止。
- 不实现 TaskRunner、Celery。
- 不实现前端。
- 不 commit。

## 报告

完成后写：`docs/superpowers/plans/task-3-report.md`

报告只包含：状态、变更文件、测试命令、测试结果、疑虑。