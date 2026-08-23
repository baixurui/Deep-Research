import Link from "next/link";
import { redirect } from "next/navigation";

import { IngestionTaskJump } from "../../components/ingestion-task-jump";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { ApiError, getResearchTasks } from "../../lib/api-client";
import { buildTaskIngestionPath, buildTaskPath } from "../../lib/routes";
import { reportTemplateLabel, taskStatusBadgeClass, taskStatusLabel } from "../../lib/status";
import type { ResearchTaskSummary } from "../../lib/types";

const ingestibleStatuses = new Set(["ready_for_ingestion", "ingesting"]);

export default async function IngestionIndexPage() {
  const tasks = await loadTasks();
  const ingestibleTasks = tasks.filter((task) => ingestibleStatuses.has(task.status));

  if (ingestibleTasks.length === 1) {
    redirect(buildTaskIngestionPath(ingestibleTasks[0].task_id));
  }

  return (
    <main className="mx-auto w-full max-w-5xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <p className="text-xs font-mono text-slate-400">资料接入</p>
          <h1 className="text-3xl font-semibold text-slate-950">选择研究任务</h1>
          <p className="max-w-2xl text-sm text-slate-500">资料接入绑定具体研究任务和 Shared Workspace。</p>
        </div>
        <Button asChild variant="outline">
          <Link href="/research-tasks/new">创建新任务</Link>
        </Button>
      </header>

      <section className="mb-6 overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="border-b border-slate-100 px-5 py-4">
          <h2 className="text-sm font-semibold text-slate-900">按任务 ID 打开</h2>
        </div>
        <div className="px-5 py-5">
          <IngestionTaskJump />
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <h2 className="text-sm font-semibold text-slate-900">可进入资料接入的任务</h2>
          <Badge className="bg-slate-100 text-slate-600">{ingestibleTasks.length} 个</Badge>
        </div>
        {ingestibleTasks.length === 0 ? (
          <div className="px-5 py-10 text-center">
            <p className="text-sm text-slate-500">暂无已确认研究计划的任务。</p>
            <Button asChild className="mt-4 bg-indigo-600 hover:bg-indigo-700">
              <Link href="/research-tasks/new">创建研究任务</Link>
            </Button>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {ingestibleTasks.map((task) => (
              <article key={task.task_id} className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-semibold text-slate-900">{task.industry_name}</h3>
                    <Badge className={taskStatusBadgeClass(task.status)}>{taskStatusLabel(task.status)}</Badge>
                  </div>
                  <p className="mt-1 text-sm text-slate-500">
                    {task.region} / {task.time_range} / {reportTemplateLabel(task.report_template)}
                  </p>
                  <p className="mt-1 truncate font-mono text-xs text-slate-400">{task.task_id}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Button asChild variant="outline">
                    <Link href={buildTaskPath(task.task_id)}>任务详情</Link>
                  </Button>
                  <Button asChild className="bg-indigo-600 hover:bg-indigo-700">
                    <Link href={buildTaskIngestionPath(task.task_id)}>资料接入</Link>
                  </Button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}

async function loadTasks(): Promise<ResearchTaskSummary[]> {
  try {
    return await getResearchTasks();
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return [];
    }
    throw error;
  }
}
