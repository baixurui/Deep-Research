# 任务 5 简报：搭建正式前端骨架和共享 UI 基础

工作目录：`D:\myproject\产品调研\my-project`。

## 任务目标

创建正式前端骨架，为后续把 Figma 原型迁移到 `Next.js + React + TypeScript + Tailwind CSS + shadcn/ui` 做准备。

## 必做范围

- 创建 `frontend/package.json`
- 创建 `frontend/tsconfig.json`
- 创建 `frontend/next.config.mjs`
- 创建 `frontend/.env.local.example`
- 创建 `frontend/app/layout.tsx`
- 创建 `frontend/app/page.tsx`
- 创建 `frontend/app/globals.css`
- 创建 `frontend/app/loading.tsx`
- 创建 `frontend/app/error.tsx`
- 创建 `frontend/components/ui/button.tsx`
- 创建 `frontend/components/ui/input.tsx`
- 创建 `frontend/components/ui/textarea.tsx`
- 创建 `frontend/components/ui/card.tsx`
- 创建 `frontend/components/ui/badge.tsx`
- 创建 `frontend/components/ui/dialog.tsx`
- 创建 `frontend/components/ui/separator.tsx`
- 创建 `frontend/components/app-shell.tsx`
- 创建 `frontend/lib/api-client.ts`
- 创建 `frontend/lib/types.ts`
- 创建 `frontend/lib/status.ts`
- 创建 `frontend/tests/unit/status.test.ts`
- 创建 `frontend/tests/unit/api-client.test.ts`
- 创建 `frontend/playwright.config.ts`

## 已确认前端基线

- Next.js App Router
- React
- TypeScript
- Tailwind CSS
- shadcn/ui 风格组件
- Figma 原型只作为视觉与信息架构参考，不直接作为最终生产代码

## 本任务只做什么

- 只搭前端项目骨架。
- 只做共享 UI primitives、状态映射、API client 最小工具。
- 不迁移 3 个业务页面。
- 不接真实后端流程。

## TDD 要求

先写失败测试，至少覆盖：

1. `taskStatusLabel("waiting_confirmation")` 返回 `等待确认`。
2. `taskStatusLabel("ready_for_ingestion")` 返回 `可进入资料接入`。
3. `buildTaskUrl("task_001")` 返回 `/api/v1/research-tasks/task_001`。
4. `buildPlanUrl("plan_001")` 返回 `/api/v1/research-plans/plan_001`。

测试命令：
- `cd frontend && pnpm vitest run tests/unit/status.test.ts tests/unit/api-client.test.ts`

构建命令：
- `cd frontend && pnpm build`

如果当前环境没有安装 Node 依赖，请创建完整文件并在报告中如实记录未能运行的命令。

## 范围限制

- 不做业务页面。
- 不做登录权限。
- 不做 Figma 原型迁移。
- 不改后端。
- 不 commit。

## 报告

完成后写：`docs/superpowers/plans/task-5-report.md`

报告只包含：状态、变更文件、测试命令、测试结果、疑虑。