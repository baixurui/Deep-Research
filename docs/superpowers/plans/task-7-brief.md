# 任务 7 简报：端到端联调、运行说明和最终验收

工作目录：`D:\myproject\产品调研\my-project`。

## 任务目标

补齐前后端联调说明、运行文档、环境变量说明和最终验证记录，让当前第一阶段可以交给用户本地运行和审查。

## 必做范围

- 创建 `frontend/tests/e2e/live-smoke.spec.ts`
- 修改或创建 `README.md`
- 必要时同步 `specs/001-industry-assistant-first-phase/API文档.md`
- 必要时同步 `specs/001-industry-assistant-first-phase/数据模型.md`
- 检查 `backend/.env.example`
- 检查 `frontend/.env.local.example`

## 已完成基础

- 后端任务 1-4 已完成，后端全量测试通过：`18 passed`
- 前端任务 5-6 已完成，Next build 通过，前端单测 `4 passed`
- Playwright 真实浏览器测试受当前环境缺少 Chromium 和 pnpm approve-builds 影响，不能作为当前本机硬验收项

## 文档必须说明

- 如何启动 PostgreSQL 和 Redis：`docker compose up -d`
- 如何启动后端：安装依赖后运行 FastAPI / uvicorn
- 如何启动前端：安装依赖后运行 Next.js
- 如何运行后端测试
- 如何运行前端单测
- 如何运行前端构建
- Playwright 浏览器依赖如何补：安装浏览器或运行对应安装命令
- 当前 Agent 模型路由尚未接入，`ChiefArchitect` 是确定性占位适配层
- `TaskRunner` 已有同步边界，Celery + Redis 生产队列仍为后续增强

## 验证要求

运行并记录：
- `python -m pytest -q`
- `cd frontend && ./node_modules/.bin/vitest run tests/unit/status.test.ts tests/unit/api-client.test.ts`
- `cd frontend && ./node_modules/.bin/next build`

如果 Playwright 无法跑通，报告里必须如实说明环境原因。

## 范围限制

- 不继续开发新功能。
- 不补 6 个 Agent 模型路由。
- 不接真实 LLM。
- 不做完整 Celery 队列。
- 不 commit。

## 报告

完成后写：`docs/superpowers/plans/task-7-report.md`

报告只包含：状态、变更文件、测试命令、测试结果、疑虑。