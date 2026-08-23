"use client";

import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Database,
  Download,
  Edit3,
  FileJson,
  ImageIcon,
  Layers3,
  Lightbulb,
  LineChart,
  Loader2,
  Network,
  Save,
  Table2,
  X
} from "lucide-react";
import NextImage from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { FormEvent, ReactNode, SelectHTMLAttributes } from "react";
import { useEffect, useMemo, useState } from "react";

import { buildDraftChartDataUrl, buildDraftChartSvgUrl, translateApiErrorMessage, updateDraftChart } from "../lib/api-client";
import type { DraftChartSuggestion, DraftChartType, ReportChartRecipe, ResearchReportDraft } from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Dialog, DialogClose, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "./ui/dialog";
import { Input } from "./ui/input";
import { Textarea } from "./ui/textarea";

type TemplateChartGalleryProps = {
  taskId: string;
  draft: ResearchReportDraft | null;
  recipes: ReportChartRecipe[];
};

type GalleryItem = {
  recipe: ReportChartRecipe;
  chart: DraftChartSuggestion | null;
};

type ChartPointDraft = {
  evidence_id: string | null;
  included: boolean;
  label: string;
  value_text: string;
  numeric_value: string;
  unit: string;
  region: string;
  time_range: string;
  source_name: string;
  source_location: string;
};

type ChartEditState = {
  title: string;
  chart_type: DraftChartType;
  description: string;
  unit: string;
  region: string;
  time_range: string;
  summary: string;
  key_observations: string;
  review_notes: string;
  edit_note: string;
  data_points: ChartPointDraft[];
};

const chartTypeLabels: Record<string, string> = {
  table: "表格",
  line: "折线图",
  bar: "柱状图",
  network: "关系图"
};

const chartTypeOptions: DraftChartType[] = ["table", "line", "bar", "network"];

export function TemplateChartGallery({ taskId, draft, recipes }: TemplateChartGalleryProps) {
  const router = useRouter();
  const [currentDraft, setCurrentDraft] = useState<ResearchReportDraft | null>(draft);

  useEffect(() => {
    setCurrentDraft(draft);
  }, [draft]);

  const items = useMemo(() => buildGalleryItems(currentDraft, recipes), [currentDraft, recipes]);
  const stats = summarizeGallery(items);

  function chartSaved(nextDraft: ResearchReportDraft) {
    setCurrentDraft(nextDraft);
    router.refresh();
  }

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
              {currentDraft ? <Badge className="bg-blue-50 text-blue-700">草稿 v{currentDraft.version}</Badge> : <Badge className="bg-amber-50 text-amber-700">等待初稿</Badge>}
              <Badge className={stats.missing === 0 && currentDraft ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}>
                覆盖 {stats.generated}/{stats.total}
              </Badge>
            </div>
          </div>
        </div>

        <div className="grid gap-4 px-5 py-5 xl:grid-cols-2">
          {items.map((item) => (
            <RecipeCard key={item.recipe.chart_id} taskId={taskId} draft={currentDraft} recipe={item.recipe} chart={item.chart} onChartSaved={chartSaved} />
          ))}
        </div>
      </section>
    </section>
  );
}

function RecipeCard({
  taskId,
  draft,
  recipe,
  chart,
  onChartSaved
}: {
  taskId: string;
  draft: ResearchReportDraft | null;
  recipe: ReportChartRecipe;
  chart: DraftChartSuggestion | null;
  onChartSaved: (draft: ResearchReportDraft) => void;
}) {
  const generated = Boolean(draft && chart);
  const displayTitle = chart?.title ?? recipe.title;
  const displayDescription = chart?.description ?? recipe.description;
  const displayType = chart?.chart_type ?? recipe.chart_type;
  const editRevision = chart?.edit_revision ?? 0;

  return (
    <article className="overflow-hidden rounded-lg border border-slate-200 bg-white">
      <div className="border-b border-slate-100 bg-slate-50 px-4 py-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <ChartTypeBadge chartType={displayType} />
              <Badge className={generated ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}>{generated ? "已生成" : "待补数据"}</Badge>
              {editRevision > 0 && <Badge className="bg-indigo-50 text-indigo-700">已编辑 v{editRevision}</Badge>}
            </div>
            <h3 className="mt-3 break-words text-sm font-semibold leading-6 text-slate-900">{displayTitle}</h3>
          </div>
          <ChartTypeIcon chartType={displayType} />
        </div>
        <p className="mt-2 text-xs leading-5 text-slate-500">{displayDescription}</p>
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
              <ChartEditDialog taskId={taskId} draft={draft} chart={chart} onSaved={onChartSaved} />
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

function ChartEditDialog({
  taskId,
  draft,
  chart,
  onSaved
}: {
  taskId: string;
  draft: ResearchReportDraft;
  chart: DraftChartSuggestion;
  onSaved: (draft: ResearchReportDraft) => void;
}) {
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<ChartEditState>(() => seedChartEditState(chart));
  const [pending, setPending] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setState(seedChartEditState(chart));
      setErrorMessage(null);
    }
  }, [chart, open]);

  function patchState(patch: Partial<ChartEditState>) {
    setState((current) => ({ ...current, ...patch }));
  }

  function updatePoint(index: number, patch: Partial<ChartPointDraft>) {
    setState((current) => ({
      ...current,
      data_points: current.data_points.map((point, pointIndex) => (pointIndex === index ? { ...point, ...patch } : point))
    }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const validationError = validateChartEditState(state);
    if (validationError) {
      setErrorMessage(validationError);
      return;
    }

    setPending(true);
    setErrorMessage(null);
    try {
      const result = await updateDraftChart(taskId, draft.draft_id, chart.chart_id, {
        title: state.title.trim(),
        chart_type: state.chart_type,
        description: state.description.trim(),
        unit: emptyToNull(state.unit),
        region: emptyToNull(state.region),
        time_range: emptyToNull(state.time_range),
        data_points: state.data_points.map(toPointUpdate),
        interpretation: {
          summary: state.summary.trim(),
          key_observations: splitLines(state.key_observations),
          review_notes: splitLines(state.review_notes)
        },
        edit_note: emptyToNull(state.edit_note),
        edited_by: "local-user"
      });
      onSaved(result.draft);
      setOpen(false);
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "图表保存失败，请稍后重试。");
    } finally {
      setPending(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button type="button" variant="outline" size="sm" className="gap-2">
          <Edit3 className="size-4" />
          编辑
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-[92vh] max-w-4xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>编辑图表草稿</DialogTitle>
        </DialogHeader>

        <form className="mt-5 space-y-5" onSubmit={submit}>
          <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_180px]">
            <Field label="标题">
              <Input value={state.title} onChange={(event) => patchState({ title: event.target.value })} disabled={pending} />
            </Field>
            <Field label="图表类型">
              <Select value={state.chart_type} onChange={(event) => patchState({ chart_type: event.target.value as DraftChartType })} disabled={pending}>
                {chartTypeOptions.map((type) => (
                  <option key={type} value={type}>
                    {chartTypeLabels[type]}
                  </option>
                ))}
              </Select>
            </Field>
          </div>

          <Field label="说明">
            <Textarea value={state.description} onChange={(event) => patchState({ description: event.target.value })} disabled={pending} />
          </Field>

          <div className="grid gap-4 md:grid-cols-3">
            <Field label="单位">
              <Input value={state.unit} onChange={(event) => patchState({ unit: event.target.value })} disabled={pending} />
            </Field>
            <Field label="地区">
              <Input value={state.region} onChange={(event) => patchState({ region: event.target.value })} disabled={pending} />
            </Field>
            <Field label="时间范围">
              <Input value={state.time_range} onChange={(event) => patchState({ time_range: event.target.value })} disabled={pending} />
            </Field>
          </div>

          <section className="space-y-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">图表解读</h3>
            </div>
            <Field label="摘要">
              <Textarea value={state.summary} onChange={(event) => patchState({ summary: event.target.value })} disabled={pending} />
            </Field>
            <div className="grid gap-4 md:grid-cols-2">
              <Field label="关键观察">
                <Textarea value={state.key_observations} onChange={(event) => patchState({ key_observations: event.target.value })} disabled={pending} />
              </Field>
              <Field label="复核提示">
                <Textarea value={state.review_notes} onChange={(event) => patchState({ review_notes: event.target.value })} disabled={pending} />
              </Field>
            </div>
          </section>

          <section className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-sm font-semibold text-slate-900">数据点</h3>
              <Badge className="bg-slate-100 text-slate-600">{state.data_points.filter((point) => point.included).length} 个已保留</Badge>
            </div>
            <div className="space-y-3">
              {state.data_points.map((point, index) => (
                <DataPointEditor key={point.evidence_id ?? index} point={point} index={index} pending={pending} onChange={updatePoint} />
              ))}
            </div>
          </section>

          <Field label="编辑说明">
            <Input value={state.edit_note} onChange={(event) => patchState({ edit_note: event.target.value })} disabled={pending} />
          </Field>

          {errorMessage && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">
              {errorMessage}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-end gap-2 border-t border-slate-100 pt-5">
            <DialogClose asChild>
              <Button type="button" variant="outline" className="gap-2" disabled={pending}>
                <X className="size-4" />
                取消
              </Button>
            </DialogClose>
            <Button type="submit" className="gap-2 bg-blue-600 hover:bg-blue-700" disabled={pending}>
              {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <Save className="size-4" />}
              保存图表
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function DataPointEditor({
  point,
  index,
  pending,
  onChange
}: {
  point: ChartPointDraft;
  index: number;
  pending: boolean;
  onChange: (index: number, patch: Partial<ChartPointDraft>) => void;
}) {
  return (
    <div className={`rounded-lg border px-3 py-3 ${point.included ? "border-slate-200 bg-white" : "border-slate-100 bg-slate-50 opacity-75"}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
          <input
            type="checkbox"
            className="size-4 rounded border-slate-300 text-blue-600"
            checked={point.included}
            disabled={pending}
            onChange={(event) => onChange(index, { included: event.target.checked })}
          />
          保留数据点
        </label>
        <span className="max-w-full break-words text-xs text-slate-400">{point.evidence_id}</span>
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-[minmax(0,1.3fr)_130px_120px]">
        <Field label="标签">
          <Input value={point.label} onChange={(event) => onChange(index, { label: event.target.value })} disabled={pending || !point.included} />
        </Field>
        <Field label="数值">
          <Input value={point.numeric_value} onChange={(event) => onChange(index, { numeric_value: event.target.value })} disabled={pending || !point.included} />
        </Field>
        <Field label="单位">
          <Input value={point.unit} onChange={(event) => onChange(index, { unit: event.target.value })} disabled={pending || !point.included} />
        </Field>
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-3">
        <Field label="文本值">
          <Input value={point.value_text} onChange={(event) => onChange(index, { value_text: event.target.value })} disabled={pending || !point.included} />
        </Field>
        <Field label="地区">
          <Input value={point.region} onChange={(event) => onChange(index, { region: event.target.value })} disabled={pending || !point.included} />
        </Field>
        <Field label="时间">
          <Input value={point.time_range} onChange={(event) => onChange(index, { time_range: event.target.value })} disabled={pending || !point.included} />
        </Field>
      </div>
    </div>
  );
}

function ChartPreview({ draft, chart }: { draft: ResearchReportDraft; chart: DraftChartSuggestion }) {
  const src = chartPreviewUrl(chart.preview_url ?? buildDraftChartSvgUrl(draft.task_id, draft.draft_id, chart.chart_id), chart);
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

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block space-y-2">
      <span className="text-xs font-semibold text-slate-500">{label}</span>
      {children}
    </label>
  );
}

function Select({ children, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className="flex h-10 w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-sm text-slate-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
      {...props}
    >
      {children}
    </select>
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

function seedChartEditState(chart: DraftChartSuggestion): ChartEditState {
  return {
    title: chart.title,
    chart_type: normalizeChartType(chart.chart_type),
    description: chart.description,
    unit: chart.unit ?? "",
    region: chart.region ?? "",
    time_range: chart.time_range ?? "",
    summary: chart.interpretation?.summary ?? "",
    key_observations: joinLines(chart.interpretation?.key_observations ?? []),
    review_notes: joinLines(chart.interpretation?.review_notes ?? []),
    edit_note: "",
    data_points: chart.data_points.map(seedPointDraft)
  };
}

function seedPointDraft(point: Record<string, unknown>): ChartPointDraft {
  return {
    evidence_id: readString(point.evidence_id),
    included: true,
    label: readString(point.label) ?? readString(point.subject) ?? "数据点",
    value_text: readString(point.value_text) ?? "",
    numeric_value: readNumberInput(point.numeric_value),
    unit: readString(point.unit) ?? "",
    region: readString(point.region) ?? "",
    time_range: readString(point.time_range) ?? "",
    source_name: readString(point.source_name) ?? "",
    source_location: readString(point.source_location) ?? ""
  };
}

function validateChartEditState(state: ChartEditState): string | null {
  if (!state.title.trim()) {
    return "请填写图表标题。";
  }
  if (!state.description.trim()) {
    return "请填写图表说明。";
  }
  if (!state.summary.trim()) {
    return "请填写图表解读摘要。";
  }
  const includedPoints = state.data_points.filter((point) => point.included);
  if (includedPoints.length === 0) {
    return "请至少保留一个数据点。";
  }
  for (const point of includedPoints) {
    if (!point.label.trim()) {
      return "请填写已保留数据点的标签。";
    }
    if (point.numeric_value.trim() && Number.isNaN(Number(point.numeric_value.trim()))) {
      return "数据点数值必须是有效数字。";
    }
  }
  return null;
}

function toPointUpdate(point: ChartPointDraft) {
  return {
    evidence_id: point.evidence_id,
    included: point.included,
    label: point.label.trim(),
    value_text: emptyToNull(point.value_text),
    numeric_value: point.numeric_value.trim() ? Number(point.numeric_value.trim()) : null,
    unit: emptyToNull(point.unit),
    region: emptyToNull(point.region),
    time_range: emptyToNull(point.time_range),
    source_name: emptyToNull(point.source_name),
    source_location: emptyToNull(point.source_location)
  };
}

function normalizeChartType(value: string): DraftChartType {
  return chartTypeOptions.includes(value as DraftChartType) ? (value as DraftChartType) : "table";
}

function chartPreviewUrl(baseUrl: string, chart: DraftChartSuggestion): string {
  const version = chart.asset_checksum ?? chart.generated_at ?? chart.last_edited_at ?? String(chart.edit_revision ?? "");
  return version ? `${baseUrl}?v=${encodeURIComponent(version)}` : baseUrl;
}

function splitLines(value: string): string[] {
  return value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

function joinLines(values: string[]): string {
  return values.join("\n");
}

function emptyToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

function readString(value: unknown): string | null {
  return typeof value === "string" && value.trim() ? value : null;
}

function readNumberInput(value: unknown): string {
  return typeof value === "number" && Number.isFinite(value) ? String(value) : "";
}
