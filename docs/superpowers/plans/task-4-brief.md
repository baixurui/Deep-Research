# 任务 4 简报：实现计划生成、确认、终止与 TaskRunner / Celery 适配

工作目录：`D:\myproject\产品调研\my-project`。

## 任务目标

实现第一阶段的研究计划生成、计划确认、修改、终止，并补上 `TaskRunner` 与 Celery 的适配边界。

## 必做范围

- `POST /api/v1/research-tasks/{task_id}/plans`
- `GET /api/v1/research-plans/{plan_id}`
- `POST /api/v1/research-plans/{plan_id}/confirmations`
- `POST /api/v1/research-tasks/{task_id}/terminate`
- `TaskRunner` 同步执行与 Celery 执行切换层
- `ChiefArchitect` 计划生成适配层
- 留痕写入

## 已有基础

任务 1、任务 2、任务 3 已完成：
- 后端基础设施、健康检查
- 领域模型、schema、迁移
- 任务创建、工作区初始化、任务查询、工作区查询 API

请复用已有模型、仓储和服务，不要重写它们。

## 业务语义

### 计划生成

- 研究计划由 `ChiefArchitect` 生成。
- 研究计划必须包含固定 5 个假设。
- 计划生成后状态进入 `waiting_confirmation`。
- 返回 `plan_id`、`task_id`、`status`、`handoff_to` 等最小字段。

### 计划确认

允许动作：
- `confirm`
- `modify`
- `terminate`

确认后：
- `confirm`：任务状态进入 `ready_for_ingestion`
- `modify`：记录修改意见，计划仍保持待确认或进入修改态，具体实现需与模型一致，但不得直接进入资料接入
- `terminate`：任务状态进入 `cancelled`

### 终止任务

- 终止任务必须保留原因。
- 终止后不得继续生成计划或进入后续流程。

## TaskRunner 规则

- 业务代码不直接依赖 Celery，而是调用 `TaskRunner`。
- 第一阶段默认允许同步执行。
- 代码结构必须预留将来切换到 Celery 的入口，但不强制完整生产队列部署。

## TDD 要求

先写失败测试，至少覆盖：
1. 生成计划成功后返回 `plan_id` 与 `status`。
2. 生成计划后包含 5 个假设。
3. `confirm` 动作把任务状态推进到 `ready_for_ingestion`。
4. `modify` 动作写入确认记录。
5. `terminate` 动作把任务状态推进到 `cancelled`。
6. `TaskRunner` 默认同步执行可被测试替换。

测试命令：
- `cd backend && python -m pytest tests/api/test_research_plans.py -q`
- `cd backend && python -m pytest tests/services/test_planning_service.py -q`

## 范围限制

- 不做正式前端。
- 不做任务列表页。
- 不做后续资料接入或报告生成实现。
- 不 commit。

## 报告

完成后写：`docs/superpowers/plans/task-4-report.md`

报告只包含：状态、变更文件、测试命令、测试结果、疑虑。