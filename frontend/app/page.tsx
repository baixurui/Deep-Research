import { AlertCircle, ArrowRight, BarChart3, CheckCircle2, Database, FileArchive, FileText, Layers3, Plus, ShieldCheck } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { ApiError, getResearchTasks, translateApiErrorMessage } from "../lib/api-client";
import { buildPlanConfirmationPath, buildTaskDraftPath, buildTaskIngestionPath, buildTaskPath } from "../lib/routes";
import {
  exportFormatLabel,
  qualityReviewStatusBadgeClass,
  qualityReviewStatusLabel,
  reportTemplateLabel,
  taskStatusBadgeClass,
  taskStatusLabel,
  workspacePoolStatusBadgeClass,
  workspacePoolStatusLabel
} from "../lib/status";
import type { ResearchTaskSummary, TaskWorkspaceSummary, WorkspacePoolStatus } from "../lib/types";

type TaskLoadResult = {
  tasks: ResearchTaskSummary[];
  errorMessage: string | null;
};

export default async function HomePage() {
  const { tasks, errorMessage } = await loadTasks();
  const stats = summarizeTasks(tasks);
  const deliveredTasks = tasks.filter((task) => task.workflow_summary.latest.export_id).slice(0, 4);

  return (
    <main className="mx-auto w-full max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <p className="text-xs font-mono text-slate-400">行业信息助手 / 任务工作台</p>
          <h1 className="text-3xl font-semibold text-slate-950">任务工作台</h1>
          <p className="max-w-2xl text-sm leading-6 text-slate-500">查看研究任务的阶段状态、资料与证据沉淀、报告交付进度和下一步动作。</p>
        </div>
        <Button asChild className="gap-2 bg-indigo-600 hover:bg-indigo-700">
          <Link href="/research-tasks/new">
            <Plus className="size-4" aria-hidden="true" />
            新建任务
          </Link>
        </Button>
      </header>

      {errorMessage ? (
        <LoadError message={errorMessage} />
      ) : (
        <div className="space-y-6">
          <section className="grid gap-3 md:grid-cols-4">
            <SummaryStat label="任务总数" value={stats.total} icon={<Layers3 className="size-4" />} />
            <SummaryStat label="等待确认" value={stats.waitingConfirmation} tone="amber" icon={<AlertCircle className="size-4" />} />
            <SummaryStat label="推进中" value={stats.active} tone="blue" icon={<BarChart3 className="size-4" />} />
            <SummaryStat label="已交付" value={stats.delivered} tone="emerald" icon={<CheckCircle2 className="size-4" />} />
          </section>

          {tasks.length === 0 ? (
            <EmptyState />
          ) : (
            <section className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="text-sm font-semibold text-slate-900">研究任务</h2>
                  <Badge className="bg-slate-100 text-slate-600">{tasks.length} 个任务</Badge>
                </div>
                <div className="space-y-4">
                  {tasks.map((task) => (
                    <TaskCard key={task.task_id} task={task} />
                  ))}
                </div>
              </div>
              <aside className="space-y-5">
                <PipelineOverview tasks={tasks} />
                <LatestDeliveryPanel tasks={deliveredTasks} />
              </aside>
            </section>
          )}
        </div>
      )}
    </main>
  );
}

async function loadTasks(): Promise<TaskLoadResult> {
  try {
    return { tasks: await getResearchTasks(), errorMessage: null };
  } catch (error) {
    if (error instanceof ApiError) {
      return { tasks: [], errorMessage: error.message };
    }
    return { tasks: [], errorMessage: error instanceof Error ? translateApiErrorMessage(error.message) : "任务列表加载失败，请稍后重试。" };
  }
}

function TaskCard({ task }: { task: ResearchTaskSummary }) {
  const summary = task.workflow_summary;
  const counts = summary.counts;
  const href = buildNextStepHref(task);

  return (
    <article className="rounded-lg border border-slate-200 bg-white px-5 py-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="break-words text-lg font-semibold text-slate-950">{task.industry_name}</h3>
            <Badge className={taskStatusBadgeClass(task.status)}>{taskStatusLabel(task.status)}</Badge>
            <Badge className={stageBadgeClass(summary.stage)}>{summary.stage_label}</Badge>
          </div>
          <p className="text-sm text-slate-500">
            {task.region} / {task.time_range} / {reportTemplateLabel(task.report_template)}
          </p>
          <p className="break-all font-mono text-xs text-slate-400">{task.task_id}</p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <Button asChild variant="outline" size="sm">
            <Link href={buildTaskPath(task.task_id)}>详情</Link>
          </Button>
          <Button asChild size="sm" className="gap-2 bg-indigo-600 hover:bg-indigo-700">
            <Link href={href}>
              {summary.next_step.label}
              <ArrowRight className="size-4" aria-hidden="true" />
            </Link>
          </Button>
        </div>
      </div>

      <div className="mt-5">
        <div className="flex items-center justify-between gap-3 text-xs text-slate-500">
          <span>{summary.next_step.description}</span>
          <span className="font-mono">{summary.progress_percent}%</span>
        </div>
        <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100">
          <div className={`h-full rounded-full ${stageProgressClass(summary.stage)}`} style={{ width: `${clampPercent(summary.progress_percent)}%` }} />
        </div>
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-3 xl:grid-cols-6">
        <CountPill label="来源" value={counts.source_count} detail={`${counts.ready_source_count} 可用`} icon={<Database className="size-4" />} />
        <CountPill label="证据" value={counts.evidence_count} icon={<FileText className="size-4" />} />
        <CountPill label="草稿" value={counts.draft_count} detail={summary.latest.draft_version ? `v${summary.latest.draft_version}` : "-"} icon={<FileText className="size-4" />} />
        <CountPill label="图表" value={counts.chart_count} icon={<BarChart3 className="size-4" />} />
        <CountPill label="审核" value={counts.quality_review_count} detail={summary.latest.quality_score !== null ? `${summary.latest.quality_score} 分` : "-"} icon={<ShieldCheck className="size-4" />} />
        <CountPill label="导出" value={counts.export_count} icon={<FileArchive className="size-4" />} />
      </div>

      <div className="mt-5 flex flex-wrap gap-2">
        <WorkspaceStatus label="来源池" status={summary.workspace.source_pool_status} />
        <WorkspaceStatus label="证据池" status={summary.workspace.evidence_pool_status} />
        <WorkspaceStatus label="草稿池" status={summary.workspace.draft_pool_status} />
        <WorkspaceStatus label="图表池" status={summary.workspace.chart_pool_status} />
        <WorkspaceStatus label="审核池" status={summary.workspace.review_record_status} />
      </div>
    </article>
  );
}

function PipelineOverview({ tasks }: { tasks: ResearchTaskSummary[] }) {
  const stages = summarizeStages(tasks);
  return (
    <section className="rounded-lg border border-slate-200 bg-white px-5 py-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-slate-900">阶段分布</h2>
        <Badge className="bg-slate-100 text-slate-600">{tasks.length}</Badge>
      </div>
      <div className="mt-4 space-y-3">
        {stages.map((stage) => (
          <div key={stage.key}>
            <div className="flex items-center justify-between gap-3 text-xs">
              <span className="text-slate-600">{stage.label}</span>
              <span className="font-mono text-slate-400">{stage.count}</span>
            </div>
            <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100">
              <div className={stage.colorClass} style={{ width: `${tasks.length > 0 ? Math.round((stage.count / tasks.length) * 100) : 0}%` }} />
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

function LatestDeliveryPanel({ tasks }: { tasks: ResearchTaskSummary[] }) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white px-5 py-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-slate-900">最近交付</h2>
        <FileArchive className="size-4 text-slate-400" aria-hidden="true" />
      </div>
      {tasks.length === 0 ? (
        <p className="mt-4 text-sm text-slate-400">暂无交付包</p>
      ) : (
        <div className="mt-4 space-y-4">
          {tasks.map((task) => {
            const latest = task.workflow_summary.latest;
            return (
              <Link key={task.task_id} href={buildTaskDraftPath(task.task_id)} className="block rounded-md border border-slate-100 px-3 py-3 hover:bg-slate-50">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium text-slate-900">{task.industry_name}</p>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge className="bg-slate-100 text-slate-600">{reportTemplateLabel(task.report_template)}</Badge>
                    {latest.export_format && <Badge className="bg-blue-50 text-blue-700">{exportFormatLabel(latest.export_format)}</Badge>}
                  </div>
                </div>
                <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  {latest.quality_review_status && (
                    <Badge className={qualityReviewStatusBadgeClass(latest.quality_review_status)}>
                      {qualityReviewStatusLabel(latest.quality_review_status)}
                    </Badge>
                  )}
                  {latest.quality_score !== null && <span>{latest.quality_score} 分</span>}
                  {latest.draft_version && <span>草稿 v{latest.draft_version}</span>}
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </section>
  );
}

function EmptyState() {
  return (
    <section className="rounded-lg border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
      <div className="mx-auto flex size-12 items-center justify-center rounded-full bg-indigo-50 text-indigo-700">
        <Plus className="size-5" aria-hidden="true" />
      </div>
      <h2 className="mt-4 text-lg font-semibold text-slate-950">暂无研究任务</h2>
      <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">创建第一个行业研究任务后，这里会显示计划确认、资料接入、证据抽取、报告生成和版本导出进度。</p>
      <Button asChild className="mt-5 gap-2 bg-indigo-600 hover:bg-indigo-700">
        <Link href="/research-tasks/new">
          <Plus className="size-4" aria-hidden="true" />
          创建研究任务
        </Link>
      </Button>
    </section>
  );
}

function LoadError({ message }: { message: string }) {
  return (
    <section className="rounded-lg border border-red-200 bg-red-50 px-5 py-4 text-sm text-red-700" role="alert">
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <p>{message}</p>
      </div>
    </section>
  );
}

function SummaryStat({
  label,
  value,
  tone = "slate",
  icon
}: {
  label: string;
  value: number;
  tone?: "slate" | "emerald" | "blue" | "amber";
  icon: ReactNode;
}) {
  const colorClass = {
    slate: "text-slate-900",
    emerald: "text-emerald-700",
    blue: "text-blue-700",
    amber: "text-amber-700"
  }[tone];
  return (
    <section className="rounded-lg border border-slate-200 bg-white px-5 py-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-xs font-semibold uppercase text-slate-400">{label}</p>
        <span className={colorClass}>{icon}</span>
      </div>
      <p className={`mt-2 text-2xl font-semibold ${colorClass}`}>{value}</p>
    </section>
  );
}

function CountPill({ label, value, detail, icon }: { label: string; value: number; detail?: string; icon: ReactNode }) {
  return (
    <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-3">
      <div className="flex items-center justify-between gap-2 text-slate-500">
        <span className="text-xs">{label}</span>
        {icon}
      </div>
      <p className="mt-2 text-lg font-semibold text-slate-900">{value}</p>
      {detail && <p className="mt-1 truncate text-xs text-slate-400">{detail}</p>}
    </div>
  );
}

function WorkspaceStatus({ label, status }: { label: string; status: TaskWorkspaceSummary[keyof TaskWorkspaceSummary] }) {
  if (!isWorkspacePoolStatus(status)) {
    return <Badge className="bg-slate-100 text-slate-500">{label} -</Badge>;
  }
  return <Badge className={workspacePoolStatusBadgeClass(status)}>{label} {workspacePoolStatusLabel(status)}</Badge>;
}

function buildNextStepHref(task: ResearchTaskSummary): string {
  const nextStep = task.workflow_summary.next_step;
  if (nextStep.target === "plan_confirmation" && nextStep.target_id) {
    return buildPlanConfirmationPath(nextStep.target_id);
  }
  if (nextStep.target === "ingestion") {
    return buildTaskIngestionPath(task.task_id);
  }
  if (nextStep.target === "draft") {
    return buildTaskDraftPath(task.task_id);
  }
  return buildTaskPath(task.task_id);
}

function summarizeTasks(tasks: ResearchTaskSummary[]) {
  return {
    total: tasks.length,
    waitingConfirmation: tasks.filter((task) => task.workflow_summary.stage === "plan_confirmation").length,
    active: tasks.filter((task) => !["cancelled", "delivered"].includes(task.workflow_summary.stage)).length,
    delivered: tasks.filter((task) => task.workflow_summary.stage === "delivered").length
  };
}

function summarizeStages(tasks: ResearchTaskSummary[]) {
  const labels = new Map<string, { label: string; count: number; colorClass: string }>();
  for (const task of tasks) {
    const stage = task.workflow_summary.stage;
    const current = labels.get(stage) ?? { label: task.workflow_summary.stage_label, count: 0, colorClass: stageProgressClass(stage) };
    current.count += 1;
    labels.set(stage, current);
  }
  return Array.from(labels.entries())
    .map(([key, value]) => ({ key, ...value }))
    .sort((left, right) => right.count - left.count || left.label.localeCompare(right.label, "zh-CN"));
}

function stageBadgeClass(stage: string): string {
  if (stage === "delivered") {
    return "bg-emerald-50 text-emerald-700";
  }
  if (stage === "plan_confirmation" || stage === "human_review") {
    return "bg-amber-50 text-amber-700";
  }
  if (stage === "cancelled" || stage === "workspace") {
    return "bg-red-50 text-red-700";
  }
  return "bg-blue-50 text-blue-700";
}

function stageProgressClass(stage: string): string {
  if (stage === "delivered") {
    return "bg-emerald-500";
  }
  if (stage === "plan_confirmation" || stage === "human_review") {
    return "bg-amber-500";
  }
  if (stage === "cancelled" || stage === "workspace") {
    return "bg-red-500";
  }
  return "bg-indigo-500";
}

function clampPercent(value: number): number {
  return Math.min(100, Math.max(0, value));
}

function isWorkspacePoolStatus(value: unknown): value is WorkspacePoolStatus {
  return value === "empty" || value === "ready" || value === "active" || value === "blocked";
}
