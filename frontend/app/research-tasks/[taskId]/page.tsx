import Link from "next/link";
import { notFound } from "next/navigation";

import { AgentRunTimeline } from "../../../components/agent-run-timeline";
import { SharedWorkspaceSummary } from "../../../components/shared-workspace-summary";
import { TaskLifecycleActions } from "../../../components/task-lifecycle-actions";
import { TaskStatusCard } from "../../../components/task-status-card";
import { ApiError, getAgentRunsForTask, getLatestPlanForTask, getResearchTask, getSharedWorkspace } from "../../../lib/api-client";
import { buildTaskDraftPath, buildTaskIngestionPath, buildTaskKnowledgeGraphPath } from "../../../lib/routes";
import { isPlanWaitingConfirmation, reportTemplateDescription, reportTemplateLabel, taskStatusLabel } from "../../../lib/status";
import type { AgentRun, ResearchPlan, SharedWorkspace } from "../../../lib/types";

export default async function ResearchTaskDetailPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = await params;
  const task = await loadTask(taskId);
  const workspace = task.workspace_id ? await loadWorkspace(task.workspace_id) : null;
  const latestPlan = await loadLatestPlan(task.task_id);
  const agentRuns = await loadAgentRuns(task.task_id);
  const isWaitingForPlanConfirmation = latestPlan ? isPlanWaitingConfirmation(latestPlan.status) : false;

  return (
    <main className="mx-auto w-full max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <p className="text-xs font-mono text-slate-400">任务管理 / {task.task_id}</p>
          <h1 className="text-3xl font-semibold text-slate-950">{task.industry_name}</h1>
        </div>
        {latestPlan ? (
          <Link
            href={`/research-plans/${latestPlan.plan_id}/confirm`}
            className="inline-flex items-center justify-center rounded-md bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-indigo-700"
          >
            {isWaitingForPlanConfirmation ? "查看研究计划" : "查看已确认计划"}
          </Link>
        ) : (
          <span className="inline-flex items-center justify-center rounded-md border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-400">
            暂无研究计划
          </span>
        )}
      </header>

      <div className="mb-6 flex justify-end">
        <Link
          href={buildTaskKnowledgeGraphPath(task.task_id)}
          className="inline-flex items-center justify-center rounded-md border border-indigo-200 bg-indigo-50 px-4 py-2 text-sm font-semibold text-indigo-700 transition-colors hover:bg-indigo-100"
        >
          查看知识图谱
        </Link>
      </div>

      {latestPlan && isWaitingForPlanConfirmation && (
        <div className="mb-6 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4">
          <p className="text-sm font-semibold text-amber-800">研究计划已生成，等待确认</p>
          <p className="mt-1 text-xs text-amber-700">ChiefArchitect 已完成研究计划规划。确认前不会进入资料接入阶段。</p>
        </div>
      )}

      {latestPlan && latestPlan.status === "confirmed" && (
        <div className="mb-6 rounded-xl border border-emerald-200 bg-emerald-50 px-5 py-4">
          <p className="text-sm font-semibold text-emerald-800">研究计划已确认</p>
          <p className="mt-1 text-xs text-emerald-700">任务已完成第一阶段确认，可进入资料接入准备。</p>
          <Link
            href={buildTaskIngestionPath(task.task_id)}
            className="mt-3 inline-flex items-center justify-center rounded-md bg-emerald-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-emerald-700"
          >
            进入资料接入
          </Link>
          <Link
            href={buildTaskDraftPath(task.task_id)}
            className="ml-2 mt-3 inline-flex items-center justify-center rounded-md border border-emerald-200 bg-white px-4 py-2 text-sm font-semibold text-emerald-700 transition-colors hover:bg-emerald-50"
          >
            查看报告初稿
          </Link>
        </div>
      )}

      <section className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div className="space-y-5">
          <TaskStatusCard status={task.status} />
          <section className="rounded-xl border border-slate-200 bg-white px-6 py-5">
            <h2 className="mb-4 text-xs font-semibold uppercase tracking-widest text-slate-400">任务信息</h2>
            <div className="grid gap-4 sm:grid-cols-3">
              <Info label="任务 ID" value={task.task_id} mono />
              <Info label="工作区 ID" value={task.workspace_id ?? "未初始化"} mono />
              <Info label="行业名称" value={task.industry_name} />
              <Info label="报告模板" value={reportTemplateLabel(task.report_template)} helper={reportTemplateDescription(task.report_template)} />
              <Info label="地区" value={task.region} />
              <Info label="时间范围" value={task.time_range} />
              <Info label="当前状态" value={taskStatusLabel(task.status)} />
              <Info label="研究目的" value={task.research_goal} block />
              <Info label="目标读者" value={task.target_audience} />
              <Info label="排除范围" value={task.exclusion_scope} block />
            </div>
          </section>
          <AgentRunTimeline runs={agentRuns} />
        </div>
        <div className="space-y-6">
          <SharedWorkspaceSummary workspaceId={task.workspace_id ?? "未初始化"} workspace={workspace} />
          <TaskLifecycleActions taskId={task.task_id} status={task.status} />
        </div>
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

async function loadAgentRuns(taskId: string): Promise<AgentRun[]> {
  try {
    return await getAgentRunsForTask(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return [];
    }
    throw error;
  }
}

function Info({ label, value, helper, mono, block }: { label: string; value: string; helper?: string; mono?: boolean; block?: boolean }) {
  return (
    <div className={block ? "sm:col-span-3" : ""}>
      <p className="text-xs text-slate-400">{label}</p>
      <p className={`mt-1 text-sm leading-6 text-slate-800 ${mono ? "font-mono" : ""}`}>{value}</p>
      {helper && <p className="mt-1 text-xs leading-5 text-slate-500">{helper}</p>}
    </div>
  );
}
