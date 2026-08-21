# 任务 6 简报：把 Figma 原型收敛成正式前端页面

工作目录：`D:\myproject\产品调研\my-project`。

## 任务目标

把已确认可直接使用的 Figma 修改版原型，迁移为正式 `Next.js + React + TypeScript + Tailwind + shadcn/ui 风格` 前端页面。

## Figma 原型来源

原型目录：
`D:\BaiduNetdiskDownload\xwechat_files\wxid_od8qcd3ozl5322_b667\msg\file\2026-08\行业信息助手前端设计(1)`

重点参考：
- `src/pages/CreateTask.tsx`
- `src/pages/TaskDetail.tsx`
- `src/pages/PlanConfirmation.tsx`
- `src/components/StatusBadge.tsx`
- `src/components/StepBar.tsx`
- `src/components/WorkspaceSummary.tsx`

## 必做范围

创建正式页面：
- `frontend/app/research-tasks/new/page.tsx`
- `frontend/app/research-tasks/[taskId]/page.tsx`
- `frontend/app/research-plans/[planId]/confirm/page.tsx`

创建业务组件：
- `frontend/components/research-task-form.tsx`
- `frontend/components/task-status-card.tsx`
- `frontend/components/shared-workspace-summary.tsx`
- `frontend/components/research-plan-viewer.tsx`
- `frontend/components/plan-confirmation-actions.tsx`

创建测试：
- `frontend/tests/e2e/create-task.spec.ts`
- `frontend/tests/e2e/task-detail.spec.ts`
- `frontend/tests/e2e/plan-confirmation.spec.ts`

## 页面语义

### 创建研究任务页

字段顺序固定：
- 行业名称
- 研究地区
- 时间范围
- 研究目的
- 目标读者
- 排除范围

页面需说明：
`创建任务 → 初始化工作区 → 生成研究计划 → 用户确认`

### 任务详情页

展示：
- 任务 ID
- 工作区 ID
- 行业名称
- 地区
- 时间范围
- 研究目的
- 目标读者
- 排除范围
- 当前状态
- Shared Workspace 摘要
- 等待确认状态下突出「查看研究计划」

### 研究计划确认页

展示：
- 研究假设
- 报告大纲
- Agent 分工
- 阶段计划
- 交接对象
- 计划确认操作区

操作区必须分层：
- 主操作：确认研究计划
- 次操作：提交修改意见
- 危险操作：终止任务

## Agent 名称

必须使用：
- `ChiefArchitect`
- `DeepScout`
- `DataAnalyst`
- `CodeWizard`
- `LeadWriter`
- `CriticMaster`

## 状态文案

主任务状态只使用：
- `已创建`
- `规划中`
- `等待确认`
- `可进入资料接入`

状态码映射复用 `frontend/lib/status.ts`。

## TDD / 验证要求

先写失败测试，至少覆盖：
1. 创建任务页面出现 `创建行业研究任务` 和 `创建研究任务` 按钮。
2. 任务详情页展示 Shared Workspace 摘要。
3. 研究计划确认页展示 6 个 Agent 名称。
4. 研究计划确认页存在确认、修改、终止三个操作。

测试命令：
- `cd frontend && pnpm playwright test tests/e2e/create-task.spec.ts tests/e2e/task-detail.spec.ts tests/e2e/plan-confirmation.spec.ts`

构建命令：
- `cd frontend && pnpm build`

如果 `pnpm approve-builds` 阻断指定命令，可用本地二进制验证，并在报告中如实说明。

## 范围限制

- 不做真实登录。
- 不做完整任务列表。
- 不做 Agent 模型路由。
- 不改后端。
- 不 commit。

## 报告

完成后写：`docs/superpowers/plans/task-6-report.md`

报告只包含：状态、变更文件、测试命令、测试结果、疑虑。