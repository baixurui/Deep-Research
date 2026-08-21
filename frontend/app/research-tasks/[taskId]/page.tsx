import Link from "next/link";

import { SharedWorkspaceSummary } from "../../../components/shared-workspace-summary";
import { TaskStatusCard } from "../../../components/task-status-card";

const task = {
  taskId: "TASK-2024-0847",
  workspaceId: "WS-2024-0847-A",
  industryName: "中国新能源汽车行业",
  region: "中国大陆",
  timeRange: "2022 年 — 2024 年",
  purpose: "评估中国新能源汽车行业的市场规模、竞争格局及未来进入机会，为投资委员会提供战略决策依据。",
  targetReader: "投资委员会成员、行业分析师",
  exclusions: "不涉及海外市场；不分析零部件供应链；不包含 A 股以外上市公司数据",
  status: "等待确认" as const,
  createdAt: "2024-11-18 09:34",
  updatedAt: "2024-11-18 09:41"
};

export default async function ResearchTaskDetailPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = await params;
  const displayTaskId = taskId || task.taskId;

  return (
    <main className="mx-auto w-full max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <p className="text-xs font-mono text-slate-400">任务管理 / {displayTaskId}</p>
          <h1 className="text-3xl font-semibold tracking-tight text-slate-950">{task.industryName}</h1>
        </div>
        <Link
          href="/research-plans/PLAN-2024-0847/confirm"
          className="inline-flex items-center justify-center rounded-md bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-indigo-700"
        >
          查看研究计划
        </Link>
      </header>

      <div className="mb-6 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4">
        <p className="text-sm font-semibold text-amber-800">研究计划已生成，等待您确认</p>
        <p className="mt-1 text-xs text-amber-700">ChiefArchitect 已完成研究计划规划。未确认前无法进入资料接入阶段。</p>
      </div>

      <section className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div className="space-y-5">
          <TaskStatusCard status={task.status} createdAt={task.createdAt} updatedAt={task.updatedAt} />
          <section className="rounded-xl border border-slate-200 bg-white px-6 py-5">
            <h2 className="mb-4 text-xs font-semibold uppercase tracking-widest text-slate-400">任务信息</h2>
            <div className="grid gap-4 sm:grid-cols-3">
              <Info label="任务 ID" value={displayTaskId} mono />
              <Info label="工作区 ID" value={task.workspaceId} mono />
              <Info label="行业名称" value={task.industryName} />
              <Info label="地区" value={task.region} />
              <Info label="时间范围" value={task.timeRange} />
              <Info label="当前状态" value={task.status} />
              <Info label="研究目的" value={task.purpose} block />
              <Info label="目标读者" value={task.targetReader} />
              <Info label="排除范围" value={task.exclusions} block />
            </div>
          </section>
        </div>
        <SharedWorkspaceSummary workspaceId={task.workspaceId} />
      </section>
    </main>
  );
}

function Info({ label, value, mono, block }: { label: string; value: string; mono?: boolean; block?: boolean }) {
  return (
    <div className={block ? "sm:col-span-3" : ""}>
      <p className="text-xs text-slate-400">{label}</p>
      <p className={`mt-1 text-sm leading-6 text-slate-800 ${mono ? "font-mono" : ""}`}>{value}</p>
    </div>
  );
}
