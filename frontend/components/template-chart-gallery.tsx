import { AlertTriangle, BarChart3, CheckCircle2, Database, Download, FileJson, ImageIcon, Layers3, Lightbulb, LineChart, Network, Table2 } from "lucide-react";
import NextImage from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";

import { buildDraftChartDataUrl, buildDraftChartSvgUrl } from "../lib/api-client";
import type { DraftChartSuggestion, ReportChartRecipe, ResearchReportDraft } from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";

type TemplateChartGalleryProps = {
  taskId: string;
  draft: ResearchReportDraft | null;
  recipes: ReportChartRecipe[];
};

type GalleryItem = {
  recipe: ReportChartRecipe;
  chart: DraftChartSuggestion | null;
};

const chartTypeLabels: Record<string, string> = {
  table: "表格",
  line: "折线图",
  bar: "柱状图",
  network: "关系图"
};

export function TemplateChartGallery({ taskId, draft, recipes }: TemplateChartGalleryProps) {
  const items = buildGalleryItems(draft, recipes);
  const stats = summarizeGallery(items);

  if (recipes.length === 0) {
    return <section className="rounded-xl border border-dashed border-slate-200 bg-white px-5 py-10 text-center text-sm text-slate-400">暂无图表库</section>;
  }

  return (
    <section className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-4">
        <Stat label="模板图表" value={stats.total} icon={<Layers3 className="size-4" />} />
        <Stat label="已生成" value={stats.generated} tone="emerald" icon={<CheckCircle2 className="size-4" />} />
        <Stat label="待补数据" value={stats.missing} tone="amber" icon={<AlertTriangle className="size-4" />} />
        <Stat label="图表类型" value={stats.typeCount} tone="blue" icon={<BarChart3 className="size-4" />} />
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">模板图表库</h2>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <Badge className="bg-slate-100 text-slate-600">{recipes.length} 个模板图表</Badge>
              {draft ? <Badge className="bg-blue-50 text-blue-700">草稿 v{draft.version}</Badge> : <Badge className="bg-amber-50 text-amber-700">等待初稿</Badge>}
              <Badge className={stats.missing === 0 && draft ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}>
                覆盖 {stats.generated}/{stats.total}
              </Badge>
            </div>
          </div>
        </div>

        <div className="grid gap-4 px-5 py-5 xl:grid-cols-2">
          {items.map((item) => (
            <RecipeCard key={item.recipe.chart_id} taskId={taskId} draft={draft} recipe={item.recipe} chart={item.chart} />
          ))}
        </div>
      </section>
    </section>
  );
}

function RecipeCard({ taskId, draft, recipe, chart }: { taskId: string; draft: ResearchReportDraft | null; recipe: ReportChartRecipe; chart: DraftChartSuggestion | null }) {
  const generated = Boolean(draft && chart);
  return (
    <article className="overflow-hidden rounded-lg border border-slate-200 bg-white">
      <div className="border-b border-slate-100 bg-slate-50 px-4 py-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <ChartTypeBadge chartType={recipe.chart_type} />
              <Badge className={generated ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}>{generated ? "已生成" : "待补数据"}</Badge>
            </div>
            <h3 className="mt-3 break-words text-sm font-semibold leading-6 text-slate-900">{recipe.title}</h3>
          </div>
          <ChartTypeIcon chartType={recipe.chart_type} />
        </div>
        <p className="mt-2 text-xs leading-5 text-slate-500">{recipe.description}</p>
      </div>

      {draft && chart ? (
        <ChartPreview draft={draft} chart={chart} />
      ) : (
        <div className="flex aspect-[16/9] items-center justify-center border-b border-slate-100 bg-white px-5 text-center text-sm text-slate-400">
          {draft ? missingReason(recipe) : "生成报告初稿后显示图表资产"}
        </div>
      )}

      <div className="px-4 py-4">
        {chart?.interpretation?.summary && (
          <div className="mb-4 border-b border-slate-100 pb-4">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-400">
              <Lightbulb className="size-4 text-amber-600" />
              图表解读
            </div>
            <p className="mt-2 text-sm leading-6 text-slate-700">{chart.interpretation.summary}</p>
            {chart.interpretation.key_observations.length > 0 && (
              <div className="mt-3 space-y-2">
                {chart.interpretation.key_observations.slice(0, 3).map((observation) => (
                  <p key={observation} className="text-xs leading-5 text-slate-500">
                    {observation}
                  </p>
                ))}
              </div>
            )}
            {chart.interpretation.review_notes.length > 0 && (
              <p className="mt-3 rounded-md bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-700">{chart.interpretation.review_notes[0]}</p>
            )}
          </div>
        )}

        <div className="grid gap-3 sm:grid-cols-2">
          <Info label="数据门槛" value={recipeThreshold(recipe)} />
          <Info label="绑定证据" value={chart ? `${chart.evidence_ids.length} 条` : "暂无"} />
          <Info label="数据点" value={chart ? `${chart.data_points.length} 个` : `至少 ${recipe.min_points} 个`} />
          <Info label="输出上限" value={`${recipe.limit} 个数据点`} />
        </div>

        {recipe.subjects.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {recipe.subjects.map((subject) => (
              <Badge key={subject} className="bg-slate-100 text-slate-600">
                {subject}
              </Badge>
            ))}
          </div>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-2">
          {draft && chart ? (
            <>
              <Button asChild variant="outline" size="sm" className="gap-2">
                <Link href={chart.preview_url ?? buildDraftChartSvgUrl(taskId, draft.draft_id, chart.chart_id)} target="_blank">
                  <ImageIcon className="size-4" />
                  SVG
                </Link>
              </Button>
              <Button asChild variant="outline" size="sm" className="gap-2">
                <Link href={chart.data_url ?? buildDraftChartDataUrl(taskId, draft.draft_id, chart.chart_id)} target="_blank">
                  <FileJson className="size-4" />
                  JSON
                </Link>
              </Button>
              <span className="inline-flex h-9 items-center gap-2 rounded-md bg-slate-50 px-3 text-xs font-medium text-slate-500">
                <Download className="size-4" />
                可下载
              </span>
            </>
          ) : (
            <span className="inline-flex h-9 items-center gap-2 rounded-md bg-amber-50 px-3 text-xs font-medium text-amber-700">
              <Database className="size-4" />
              {draft ? "等待补充证据" : "等待生成初稿"}
            </span>
          )}
        </div>
      </div>
    </article>
  );
}

function ChartPreview({ draft, chart }: { draft: ResearchReportDraft; chart: DraftChartSuggestion }) {
  const src = chart.preview_url ?? buildDraftChartSvgUrl(draft.task_id, draft.draft_id, chart.chart_id);
  return (
    <div className="aspect-[16/9] border-b border-slate-100 bg-slate-50">
      <NextImage className="h-full w-full object-contain" src={src} alt={chart.title} width={960} height={540} unoptimized />
    </div>
  );
}

function ChartTypeBadge({ chartType }: { chartType: string }) {
  return <Badge className="bg-blue-50 text-blue-700">{chartTypeLabels[chartType] ?? chartType}</Badge>;
}

function ChartTypeIcon({ chartType }: { chartType: string }) {
  const className = "size-5 text-slate-400";
  if (chartType === "line") {
    return <LineChart className={className} />;
  }
  if (chartType === "bar") {
    return <BarChart3 className={className} />;
  }
  if (chartType === "network") {
    return <Network className={className} />;
  }
  return <Table2 className={className} />;
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-slate-100 bg-slate-50 px-3 py-2">
      <p className="text-xs text-slate-400">{label}</p>
      <p className="mt-1 break-words text-sm font-semibold text-slate-800">{value}</p>
    </div>
  );
}

function Stat({
  label,
  value,
  tone = "slate",
  icon
}: {
  label: string;
  value: number;
  tone?: "slate" | "emerald" | "amber" | "blue";
  icon: ReactNode;
}) {
  const colorClass = {
    slate: "text-slate-900",
    emerald: "text-emerald-700",
    amber: "text-amber-700",
    blue: "text-blue-700"
  }[tone];

  return (
    <div className="rounded-xl border border-slate-200 bg-white px-5 py-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-xs font-semibold uppercase text-slate-400">{label}</p>
        <span className={colorClass}>{icon}</span>
      </div>
      <p className={`mt-2 text-2xl font-semibold ${colorClass}`}>{value}</p>
    </div>
  );
}

function buildGalleryItems(draft: ResearchReportDraft | null, recipes: ReportChartRecipe[]): GalleryItem[] {
  const chartById = new Map((draft?.chart_suggestions ?? []).map((chart) => [chart.chart_id, chart]));
  return recipes.map((recipe) => ({
    recipe,
    chart: chartById.get(recipe.chart_id) ?? null
  }));
}

function summarizeGallery(items: GalleryItem[]) {
  const generated = items.filter((item) => item.chart !== null).length;
  const typeCount = new Set(items.map((item) => item.recipe.chart_type)).size;
  return {
    total: items.length,
    generated,
    missing: items.length - generated,
    typeCount
  };
}

function recipeThreshold(recipe: ReportChartRecipe): string {
  const parts = [`至少 ${recipe.min_points} 个数据点`];
  if (recipe.numeric_only) {
    parts.push("需要数值");
  }
  if (recipe.require_trend) {
    parts.push("需要趋势信号");
  }
  return parts.join(" / ");
}

function missingReason(recipe: ReportChartRecipe): string {
  if (recipe.numeric_only && recipe.require_trend) {
    return "当前证据未满足数值和趋势数据门槛";
  }
  if (recipe.numeric_only) {
    return "当前证据未满足数值数据门槛";
  }
  if (recipe.require_trend) {
    return "当前证据未满足趋势数据门槛";
  }
  return "当前证据未满足该图表的数据门槛";
}
