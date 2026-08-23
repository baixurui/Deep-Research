import Link from "next/link";
import { notFound } from "next/navigation";

import { CitationTraceWorkbench } from "../../../../components/citation-trace-workbench";
import { EvidenceMapWorkbench } from "../../../../components/evidence-map-workbench";
import { HumanReviewWorkbench } from "../../../../components/human-review-workbench";
import { KnowledgeGraphWorkbench } from "../../../../components/knowledge-graph-workbench";
import { QualityReviewWorkbench } from "../../../../components/quality-review-workbench";
import { ReportExportWorkbench } from "../../../../components/report-export-workbench";
import { ReportDraftWorkbench } from "../../../../components/report-draft-workbench";
import { SharedWorkspaceSummary } from "../../../../components/shared-workspace-summary";
import { TemplateChartGallery } from "../../../../components/template-chart-gallery";
import {
  ApiError,
  getEvidenceForTask,
  getEvidenceMapForDraft,
  getExportsForDraft,
  getHumanReviewsForDraft,
  getLatestCitationsForTask,
  getLatestDraftForTask,
  getLatestExportForTask,
  getLatestHumanReviewForTask,
  getLatestKnowledgeGraphForTask,
  getLatestPlanForTask,
  getLatestQualityReviewForTask,
  getReportChartRecipes,
  getResearchTask,
  getSharedWorkspace
} from "../../../../lib/api-client";
import { buildTaskIngestionPath, buildTaskKnowledgeGraphPath, buildTaskPath } from "../../../../lib/routes";
import { reportTemplateLabel } from "../../../../lib/status";
import type {
  CitationTraceGenerationResult,
  EvidenceMap,
  HumanReviewApplyResult,
  HumanReviewRevision,
  KnowledgeGraphRead,
  QualityReviewRunResult,
  ReportChartRecipe,
  ReportExport,
  ReportExportCreateResult,
  ResearchEvidence,
  ResearchPlan,
  ResearchTask,
  ResearchReportDraft,
  SharedWorkspace
} from "../../../../lib/types";

export default async function ResearchTaskDraftPage({ params }: { params: Promise<{ taskId: string }> }) {
  const { taskId } = await params;
  const task = await loadTask(taskId);
  const workspace = task.workspace_id ? await loadWorkspace(task.workspace_id) : null;
  const [evidence, latestDraft, latestPlan, citationResult, qualityReviewResult, chartRecipes] = await Promise.all([
    loadEvidence(task.task_id),
    loadLatestDraft(task.task_id),
    loadLatestPlan(task.task_id),
    loadLatestCitationResult(task.task_id),
    loadLatestQualityReviewResult(task.task_id),
    loadReportChartRecipes(task.report_template)
  ]);
  const canGenerate = latestPlan?.status === "confirmed" && workspace?.init_status === "ready" && evidence.length > 0;
  const canTrace = workspace?.init_status === "ready" && latestDraft !== null;
  const canReview = canTrace;
  const canExport = canTrace;
  const [evidenceMap, knowledgeGraph, humanReviewResult, humanReviewHistory, latestExportResult, exportHistory] = await Promise.all([
    latestDraft ? loadEvidenceMap(task.task_id, latestDraft.draft_id) : Promise.resolve(null),
    loadLatestKnowledgeGraph(task.task_id),
    loadLatestHumanReviewResult(task.task_id),
    latestDraft ? loadHumanReviews(task.task_id, latestDraft.draft_id) : Promise.resolve([]),
    latestDraft ? loadLatestExportResultForDraft(task.task_id, latestDraft.draft_id) : Promise.resolve(null),
    latestDraft ? loadReportExports(task.task_id, latestDraft.draft_id) : Promise.resolve([])
  ]);

  return (
    <main className="mx-auto w-full max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <p className="text-xs font-mono text-slate-400">任务管理 / {task.task_id} / 报告初稿</p>
          <h1 className="text-3xl font-semibold text-slate-950">报告初稿</h1>
          <p className="max-w-2xl text-sm text-slate-500">
            {task.industry_name} / {reportTemplateLabel(task.report_template)}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href={buildTaskIngestionPath(task.task_id)}
            className="inline-flex items-center justify-center rounded-md border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
          >
            返回资料接入
          </Link>
          <Link
            href={buildTaskKnowledgeGraphPath(task.task_id)}
            className="inline-flex items-center justify-center rounded-md border border-indigo-200 bg-indigo-50 px-5 py-2.5 text-sm font-semibold text-indigo-700 transition-colors hover:bg-indigo-100"
          >
            查看完整知识图谱
          </Link>
          <Link
            href={buildTaskPath(task.task_id)}
            className="inline-flex items-center justify-center rounded-md border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
          >
            返回任务详情
          </Link>
        </div>
      </header>

      <section className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div className="space-y-5">
          <ReportDraftWorkbench
            taskId={task.task_id}
            canGenerate={canGenerate}
            evidenceCount={evidence.length}
            initialDraft={latestDraft}
            variant="full"
          />
          <TemplateChartGallery taskId={task.task_id} draft={latestDraft} recipes={chartRecipes} />
          <EvidenceMapWorkbench taskId={task.task_id} draft={latestDraft} initialMap={evidenceMap} />
          <KnowledgeGraphWorkbench taskId={task.task_id} initialGraph={knowledgeGraph} />
          <CitationTraceWorkbench taskId={task.task_id} draft={latestDraft} initialResult={citationResult} canTrace={canTrace} />
          <QualityReviewWorkbench taskId={task.task_id} draft={latestDraft} initialResult={qualityReviewResult} canReview={canReview} />
          <HumanReviewWorkbench
            taskId={task.task_id}
            draft={latestDraft}
            qualityReviewResult={qualityReviewResult}
            initialResult={humanReviewResult}
            initialHistory={humanReviewHistory}
            canApply={canReview}
          />
          <ReportExportWorkbench
            taskId={task.task_id}
            draft={latestDraft}
            qualityReviewResult={qualityReviewResult}
            initialResult={latestExportResult}
            initialHistory={exportHistory}
            canExport={canExport}
          />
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

async function loadEvidenceMap(taskId: string, draftId: string): Promise<EvidenceMap | null> {
  try {
    return await getEvidenceMapForDraft(taskId, draftId);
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
async function loadReportChartRecipes(reportTemplate: ResearchTask["report_template"]): Promise<ReportChartRecipe[]> {
  try {
    return await getReportChartRecipes(reportTemplate);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return [];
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

async function loadLatestCitationResult(taskId: string): Promise<CitationTraceGenerationResult | null> {
  try {
    return await getLatestCitationsForTask(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

async function loadLatestQualityReviewResult(taskId: string): Promise<QualityReviewRunResult | null> {
  try {
    return await getLatestQualityReviewForTask(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

async function loadLatestHumanReviewResult(taskId: string): Promise<HumanReviewApplyResult | null> {
  try {
    return await getLatestHumanReviewForTask(taskId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

async function loadHumanReviews(taskId: string, draftId: string): Promise<HumanReviewRevision[]> {
  try {
    return await getHumanReviewsForDraft(taskId, draftId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return [];
    }
    throw error;
  }
}

async function loadLatestExportResultForDraft(taskId: string, draftId: string): Promise<ReportExportCreateResult | null> {
  try {
    const result = await getLatestExportForTask(taskId);
    return result.draft_id === draftId ? result : null;
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }
    throw error;
  }
}

async function loadReportExports(taskId: string, draftId: string): Promise<ReportExport[]> {
  try {
    return await getExportsForDraft(taskId, draftId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return [];
    }
    throw error;
  }
}
