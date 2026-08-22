import Link from "next/link";
import { notFound } from "next/navigation";

import { SharedWorkspaceSummary } from "../../../../components/shared-workspace-summary";
import { TaskStatusCard } from "../../../../components/task-status-card";
import { Badge } from "../../../../components/ui/badge";
import { ApiError, getLatestPlanForTask, getResearchTask, getSharedWorkspace } from "../../../../lib/api-client";
import { buildPlanConfirmationPath, buildTaskPath } from "../../../../lib/routes";
import { planStatusBadgeClass, planStatusLabel } from "../../../../lib/status";
import type { ResearchPlan, SharedWorkspace } from "../../../../lib/types";

export default async function ResearchTaskIngestionPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = await params;
  const task = await loadTask(taskId);
  const workspace = task.workspace_id ? await loadWorkspace(task.workspace_id) : null;
  const latestPlan = await loadLatestPlan(task.task_id);
  const isReadyForIngestion = task.status === "ready_for_ingestion" && latestPlan?.status === "confirmed";

  return (
    <main className="mx-auto w-full max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <p className="text-xs font-mono text-slate-400">任务管理 / {task.task_id} / 资料接入</p>
          <h1 className="text-3xl font-semibold tracking-tight text-slate-950">资料接入准备</h1>
          <p className="max-w-2xl text-sm text-slate-500">{task.industry_name}</p>
        </div>
        <Link
          href={buildTaskPath(task.task_id)}
          className="inline-flex items-center justify-center rounded-md border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
        >
          返回任务详情
        </Link>
      </header>

      {!isReadyForIngestion ? (
        <section className="mb-6 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4">
          <p className="text-sm font-semibold text-amber-800">研究计划尚未确认</p>
          <p className="mt-1 text-xs text-amber-700">资料接入需要在计划确认后进行。</p>
          {latestPlan && (
            <Link href={buildPlanConfirmationPath(latestPlan.plan_id)} className="mt-3 inline-flex text-sm font-semibold text-amber-800 underline">
              前往确认研究计划
            </Link>
          )}
        </section>
      ) : (
        <section className="mb-6 rounded-xl border border-emerald-200 bg-emerald-50 px-5 py-4">
          <p className="text-sm font-semibold text-emerald-800">研究计划已确认，资料接入已就绪</p>
          <p className="mt-1 text-xs text-emerald-700">当前来源池为空，可在下一步接入指定 URL、白名单来源或授权文件。</p>
        </section>
      )}

      <section className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div className="space-y-5">
          <TaskStatusCard status={task.status} />
          <section className="rounded-xl border border-slate-200 bg-white px-6 py-5">
            <div className="mb-4 flex items-center justify-between gap-3">
              <h2 className="text-xs font-semibold uppercase tracking-widest text-slate-400">接入状态</h2>
              {latestPlan && <Badge className={planStatusBadgeClass(latestPlan.status)}>{planStatusLabel(latestPlan.status)}</Badge>}
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <Info label="任务 ID" value={task.task_id} mono />
              <Info label="工作区 ID" value={task.workspace_id ?? "未初始化"} mono />
              <Info label="行业名称" value={task.industry_name} />
              <Info label="研究地区" value={task.region} />
              <Info label="时间范围" value={task.time_range} />
              <Info label="来源池状态" value={workspace?.source_pool_status ?? "empty"} />
            </div>
          </section>
        </div>
        <SharedWorkspaceSummary workspaceId={task.workspace_id ?? "未初始化"} workspace={workspace} />
      </section>
    </main>
  );
}

async function loadTask(taskId: string) {
  try {
    return await getResearchTask(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      notFound();
    }
    throw error;
  }
}

async function loadWorkspace(workspaceId: string): Promise<SharedWorkspace | null> {
  try {
    return await getSharedWorkspace(workspaceId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

async function loadLatestPlan(taskId: string): Promise<ResearchPlan | null> {
  try {
    return await getLatestPlanForTask(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

function Info({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div>
      <p className="text-xs text-slate-400">{label}</p>
      <p className={`mt-1 text-sm leading-6 text-slate-800 ${mono ? "font-mono" : ""}`}>{value}</p>
    </div>
  );
}
