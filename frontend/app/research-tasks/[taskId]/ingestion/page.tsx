import Link from "next/link";
import { notFound } from "next/navigation";

import { EvidenceWorkbench } from "../../../../components/evidence-workbench";
import { ReportDraftWorkbench } from "../../../../components/report-draft-workbench";
import { SharedWorkspaceSummary } from "../../../../components/shared-workspace-summary";
import { SourceWorkspace } from "../../../../components/source-workspace";
import { TaskStatusCard } from "../../../../components/task-status-card";
import { Badge } from "../../../../components/ui/badge";
import {
  ApiError,
  getEvidenceForTask,
  getLatestDraftForTask,
  getLatestPlanForTask,
  getResearchTask,
  getSharedWorkspace,
  getSourceDiscoveryCandidates,
  getSourceDiscoveryRuns,
  getSourceDiscoverySuggestions,
  getSourcePolicy,
  getSourcesForTask
} from "../../../../lib/api-client";
import { buildPlanConfirmationPath, buildTaskPath } from "../../../../lib/routes";
import { planStatusBadgeClass, planStatusLabel, reportTemplateLabel, workspacePoolStatusLabel } from "../../../../lib/status";
import type {
  ResearchEvidence,
  ResearchPlan,
  ResearchReportDraft,
  ResearchSource,
  SharedWorkspace,
  SourceDiscoveryCandidate,
  SourceDiscoveryRun,
  SourceDiscoverySuggestion,
  SourcePolicyRead
} from "../../../../lib/types";

export default async function ResearchTaskIngestionPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = await params;
  const task = await loadTask(taskId);
  const workspace = task.workspace_id ? await loadWorkspace(task.workspace_id) : null;
  const latestPlan = await loadLatestPlan(task.task_id);
  const isPlanConfirmed = latestPlan?.status === "confirmed";
  const isWorkspaceReady = workspace?.init_status === "ready";
  const isReadyForIngestion = ["ready_for_ingestion", "ingesting"].includes(task.status) && isPlanConfirmed && isWorkspaceReady;
  const [sources, policy, evidence, latestDraft, discoveryCandidates, discoveryRuns, discoverySuggestion] = await Promise.all([
    loadSources(task.task_id),
    loadSourcePolicy(),
    loadEvidence(task.task_id),
    loadLatestDraft(task.task_id),
    loadDiscoveryCandidates(task.task_id),
    loadDiscoveryRuns(task.task_id),
    loadDiscoverySuggestion(task.task_id)
  ]);
  const canExtractEvidence = isReadyForIngestion && sources.some((source) => source.status === "ready");
  const canGenerateDraft = isReadyForIngestion && evidence.length > 0;

  return (
    <main className="mx-auto w-full max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <p className="text-xs font-mono text-slate-400">任务管理 / {task.task_id} / 资料接入</p>
          <h1 className="text-3xl font-semibold text-slate-950">资料接入准备</h1>
          <p className="max-w-2xl text-sm text-slate-500">
            {task.industry_name} / {reportTemplateLabel(task.report_template)}
          </p>
        </div>
        <Link
          href={buildTaskPath(task.task_id)}
          className="inline-flex items-center justify-center rounded-md border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
        >
          返回任务详情
        </Link>
      </header>

      {!isPlanConfirmed ? (
        <section className="mb-6 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4">
          <p className="text-sm font-semibold text-amber-800">研究计划尚未确认</p>
          <p className="mt-1 text-xs text-amber-700">资料接入需要在计划确认后进行。</p>
          {latestPlan && (
            <Link href={buildPlanConfirmationPath(latestPlan.plan_id)} className="mt-3 inline-flex text-sm font-semibold text-amber-800 underline">
              前往确认研究计划
            </Link>
          )}
        </section>
      ) : !isWorkspaceReady ? (
        <section className="mb-6 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4">
          <p className="text-sm font-semibold text-amber-800">共享工作区尚未就绪</p>
          <p className="mt-1 text-xs text-amber-700">资料接入需要等待任务工作区初始化完成后进行，请稍后刷新或返回任务详情检查状态。</p>
        </section>
      ) : (
        <section className="mb-6 rounded-xl border border-emerald-200 bg-emerald-50 px-5 py-4">
          <p className="text-sm font-semibold text-emerald-800">研究计划已确认，资料接入可执行</p>
          <p className="mt-1 text-xs text-emerald-700">
            来源池当前为 {workspacePoolStatusLabel(workspace?.source_pool_status ?? "empty")}，已登记 {sources.length} 条来源。
          </p>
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
              <Info label="报告模板" value={reportTemplateLabel(task.report_template)} />
              <Info label="研究地区" value={task.region} />
              <Info label="时间范围" value={task.time_range} />
              <Info label="来源池状态" value={workspace?.source_pool_status ?? "empty"} />
            </div>
          </section>
          <SourceWorkspace
            taskId={task.task_id}
            canIngest={isReadyForIngestion}
            initialSources={sources}
            policy={policy}
            initialDiscoveryCandidates={discoveryCandidates}
            initialDiscoveryRuns={discoveryRuns}
            discoverySuggestion={discoverySuggestion}
          />
          <EvidenceWorkbench taskId={task.task_id} canExtract={canExtractEvidence} initialEvidence={evidence} sources={sources} />
          <ReportDraftWorkbench taskId={task.task_id} canGenerate={canGenerateDraft} evidenceCount={evidence.length} initialDraft={latestDraft} />
        </div>
        <SharedWorkspaceSummary workspaceId={task.workspace_id ?? "未初始化"} workspace={workspace} />
      </section>
    </main>
  );
}

async function loadSources(taskId: string): Promise<ResearchSource[]> {
  try {
    return await getSourcesForTask(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return [];
    }
    throw error;
  }
}

async function loadDiscoveryCandidates(taskId: string): Promise<SourceDiscoveryCandidate[]> {
  try {
    return await getSourceDiscoveryCandidates(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return [];
    }
    throw error;
  }
}

async function loadDiscoveryRuns(taskId: string): Promise<SourceDiscoveryRun[]> {
  try {
    return await getSourceDiscoveryRuns(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return [];
    }
    throw error;
  }
}

async function loadDiscoverySuggestion(taskId: string): Promise<SourceDiscoverySuggestion | null> {
  try {
    return await getSourceDiscoverySuggestions(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

async function loadEvidence(taskId: string): Promise<ResearchEvidence[]> {
  try {
    return await getEvidenceForTask(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return [];
    }
    throw error;
  }
}

async function loadLatestDraft(taskId: string): Promise<ResearchReportDraft | null> {
  try {
    return await getLatestDraftForTask(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

async function loadSourcePolicy(): Promise<SourcePolicyRead> {
  return getSourcePolicy();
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
