import Link from "next/link";
import { notFound } from "next/navigation";

import { KnowledgeGraphWorkbench } from "../../../../components/knowledge-graph-workbench";
import { SharedWorkspaceSummary } from "../../../../components/shared-workspace-summary";
import {
  ApiError,
  getLatestKnowledgeGraphForTask,
  getLatestPlanForTask,
  getResearchTask,
  getSharedWorkspace
} from "../../../../lib/api-client";
import { buildTaskDraftPath, buildTaskIngestionPath, buildTaskPath } from "../../../../lib/routes";
import { reportTemplateLabel } from "../../../../lib/status";
import type { KnowledgeGraphRead, ResearchPlan, SharedWorkspace } from "../../../../lib/types";

export default async function ResearchTaskKnowledgeGraphPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = await params;
  const task = await loadTask(taskId);
  const workspace = task.workspace_id ? await loadWorkspace(task.workspace_id) : null;
  const [latestPlan, graph] = await Promise.all([loadLatestPlan(task.task_id), loadLatestKnowledgeGraph(task.task_id)]);

  return (
    <main className="mx-auto w-full max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <p className="font-mono text-xs text-slate-400">任务管理 / {task.task_id} / 知识图谱</p>
          <h1 className="text-3xl font-semibold text-slate-950">知识图谱三元组</h1>
          <p className="max-w-2xl text-sm text-slate-500">
            {task.industry_name} / {reportTemplateLabel(task.report_template)}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href={buildTaskDraftPath(task.task_id)}
            className="inline-flex items-center justify-center rounded-md border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
          >
            返回报告初稿
          </Link>
          <Link
            href={buildTaskIngestionPath(task.task_id)}
            className="inline-flex items-center justify-center rounded-md border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
          >
            资料接入
          </Link>
          <Link
            href={buildTaskPath(task.task_id)}
            className="inline-flex items-center justify-center rounded-md border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
          >
            任务详情
          </Link>
        </div>
      </header>

      {!graph && (
        <section className="mb-6 rounded-lg border border-amber-200 bg-amber-50 px-5 py-4">
          <p className="text-sm font-semibold text-amber-800">知识图谱尚未生成</p>
          <p className="mt-1 text-xs text-amber-700">请先完成资料接入、证据抽取和报告初稿生成，再进入完整知识图谱。</p>
          {latestPlan?.status === "confirmed" && (
            <Link href={buildTaskIngestionPath(task.task_id)} className="mt-3 inline-flex text-sm font-semibold text-amber-800 underline">
              前往资料接入
            </Link>
          )}
        </section>
      )}

      <section className="space-y-6">
        <KnowledgeGraphWorkbench taskId={task.task_id} initialGraph={graph} layout="full" />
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

async function loadLatestKnowledgeGraph(taskId: string): Promise<KnowledgeGraphRead | null> {
  try {
    return await getLatestKnowledgeGraphForTask(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}
