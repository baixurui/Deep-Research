"use client";

import { AlertTriangle, BarChart3, FileText, ListChecks, Loader2, RefreshCw, Wand2 } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ReactNode, SelectHTMLAttributes } from "react";
import { useMemo, useState } from "react";

import { buildDraftChartSvgUrl, generateReportDraft, translateApiErrorMessage } from "../lib/api-client";
import { buildTaskDraftPath } from "../lib/routes";
import { isReportTemplateKey, reportDraftStatusBadgeClass, reportDraftStatusLabel, reportTemplateLabel } from "../lib/status";
import type { DraftChartSuggestion, DraftSection, ResearchReportDraft } from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";

type ReportDraftWorkbenchProps = {
  taskId: string;
  canGenerate: boolean;
  evidenceCount: number;
  initialDraft: ResearchReportDraft | null;
  variant?: "compact" | "full";
};

const evidenceLimitOptions = [3, 5, 8, 12];

export function ReportDraftWorkbench({ taskId, canGenerate, evidenceCount, initialDraft, variant = "compact" }: ReportDraftWorkbenchProps) {
  const router = useRouter();
  const [draft, setDraft] = useState<ResearchReportDraft | null>(initialDraft);
  const [pending, setPending] = useState(false);
  const [force, setForce] = useState(false);
  const [maxEvidencePerSection, setMaxEvidencePerSection] = useState(5);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const stats = useMemo(() => summarizeDraft(draft, evidenceCount), [draft, evidenceCount]);
  const isFull = variant === "full";

  async function runGeneration() {
    if (!canGenerate) {
      setErrorMessage("请先完成证据抽取，再生成报告初稿。");
      return;
    }

    setPending(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const result = await generateReportDraft(taskId, {
        force,
        max_evidence_per_section: maxEvidencePerSection,
        created_by: "local-user"
      });
      setDraft(result.draft);
      setMessage(result.created ? `已生成报告初稿 v${result.draft.version}。` : `证据未变化，沿用报告初稿 v${result.draft.version}。`);
      router.refresh();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "报告初稿生成失败，请稍后重试。");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-4">
        <Stat label="可用证据" value={stats.evidenceCount} icon={<FileText className="size-4" />} />
        <Stat label="可审章节" value={stats.readySections} tone="emerald" icon={<ListChecks className="size-4" />} />
        <Stat label="待补章节" value={stats.needsEvidenceSections} tone="amber" icon={<AlertTriangle className="size-4" />} />
        <Stat label="图表草稿" value={stats.chartCount} tone="blue" icon={<BarChart3 className="size-4" />} />
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">报告初稿</h2>
            <p className="mt-1 text-xs text-slate-500">基于证据池生成 9 章 Markdown 初稿、Claim-Evidence 绑定和基础图表草稿。</p>
          </div>
          {draft ? <Badge className={reportDraftStatusBadgeClass(draft.status)}>{reportDraftStatusLabel(draft.status)}</Badge> : <Badge className="bg-slate-100 text-slate-500">未生成</Badge>}
        </div>

        <div className="grid gap-4 px-5 py-5 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
          <div className="grid gap-4 md:grid-cols-[180px_160px_minmax(0,1fr)]">
            <Field label="每章证据上限">
              <Select value={maxEvidencePerSection} onChange={(event) => setMaxEvidencePerSection(Number(event.target.value))} disabled={pending}>
                {evidenceLimitOptions.map((value) => (
                  <option key={value} value={value}>
                    {value} 条
                  </option>
                ))}
              </Select>
            </Field>
            <label className="flex h-10 items-center gap-2 self-end rounded-md border border-slate-200 bg-slate-50 px-3 text-sm text-slate-700">
              <input
                type="checkbox"
                className="size-4 rounded border-slate-300 text-indigo-600"
                checked={force}
                disabled={pending}
                onChange={(event) => setForce(event.target.checked)}
              />
              重新生成
            </label>
            {draft && !isFull && (
              <div className="self-end">
                <Button asChild variant="outline">
                  <Link href={buildTaskDraftPath(taskId)}>查看完整初稿</Link>
                </Button>
              </div>
            )}
          </div>
          <Button className="gap-2 bg-indigo-600 hover:bg-indigo-700" disabled={pending || !canGenerate} onClick={runGeneration}>
            {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : force ? <RefreshCw className="size-4" /> : <Wand2 className="size-4" />}
            生成报告初稿
          </Button>
        </div>

        {(message || errorMessage) && (
          <div
            className={`mx-5 mb-5 rounded-lg border px-4 py-3 text-sm ${
              errorMessage ? "border-red-200 bg-red-50 text-red-700" : "border-emerald-200 bg-emerald-50 text-emerald-700"
            }`}
            role="status"
          >
            {errorMessage ?? message}
          </div>
        )}
      </section>

      {draft ? (
        isFull ? (
          <FullDraftView draft={draft} />
        ) : (
          <CompactDraftView draft={draft} taskId={taskId} />
        )
      ) : (
        <section className="rounded-xl border border-dashed border-slate-200 bg-white px-5 py-10 text-center text-sm text-slate-400">暂无报告初稿</section>
      )}
    </div>
  );
}

function CompactDraftView({ draft, taskId }: { draft: ResearchReportDraft; taskId: string }) {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">{draft.title}</h2>
          <p className="mt-1 text-xs text-slate-500">
            v{draft.version} / {draftTemplateLabel(draft)} / 引用覆盖率 {readCoverageNumber(draft, "coverage_percent")}%
          </p>
        </div>
        <Button asChild variant="outline" size="sm">
          <Link href={buildTaskDraftPath(taskId)}>打开报告页</Link>
        </Button>
      </div>
      <div className="grid gap-3 px-5 py-5 lg:grid-cols-3">
        {draft.sections.slice(0, 3).map((section) => (
          <SectionCard key={section.section_id} section={section} />
        ))}
      </div>
    </section>
  );
}

function FullDraftView({ draft }: { draft: ResearchReportDraft }) {
  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
      <section className="space-y-5">
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
          <div className="border-b border-slate-100 px-5 py-4">
            <h2 className="text-sm font-semibold text-slate-900">章节结构</h2>
            <p className="mt-1 text-xs text-slate-500">
              {draftTemplateLabel(draft)} / {draft.sections.length} 个章节 / {draft.chart_suggestions.length} 个图表草稿
            </p>
          </div>
          <div className="grid gap-3 px-5 py-5 md:grid-cols-2">
            {draft.sections.map((section) => (
              <SectionCard key={section.section_id} section={section} />
            ))}
          </div>
        </section>

        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
          <div className="border-b border-slate-100 px-5 py-4">
            <h2 className="text-sm font-semibold text-slate-900">Markdown 预览</h2>
          </div>
          <pre className="max-h-[680px] overflow-auto whitespace-pre-wrap px-5 py-5 text-sm leading-7 text-slate-800">{draft.markdown}</pre>
        </section>
      </section>

      <aside className="space-y-5">
        <CoveragePanel draft={draft} />
        <ChartPanel draft={draft} />
      </aside>
    </div>
  );
}

function SectionCard({ section }: { section: DraftSection }) {
  return (
    <article className="rounded-lg border border-slate-200 bg-white px-4 py-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900">{section.title}</h3>
        <Badge className={section.status === "ready" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}>
          {section.status === "ready" ? "可审阅" : "待补证"}
        </Badge>
      </div>
      <p className="mt-2 text-sm leading-6 text-slate-600">{section.summary}</p>
      <div className="mt-3 space-y-2">
        {section.claims.slice(0, 3).map((claim) => (
          <p key={claim.claim_id} className="text-xs leading-5 text-slate-500">
            {claim.claim_text}
          </p>
        ))}
      </div>
      {section.missing_evidence_note && <p className="mt-3 text-xs leading-5 text-amber-700">{section.missing_evidence_note}</p>}
    </article>
  );
}

function CoveragePanel({ draft }: { draft: ResearchReportDraft }) {
  const fields = [
    ["章节数", readCoverageNumber(draft, "section_count")],
    ["证据数", readCoverageNumber(draft, "used_evidence_count")],
    ["Claim 数", readCoverageNumber(draft, "claim_count")],
    ["覆盖率", `${readCoverageNumber(draft, "coverage_percent")}%`]
  ];
  return (
    <section className="rounded-xl border border-slate-200 bg-white px-5 py-4">
      <h2 className="text-sm font-semibold text-slate-900">覆盖情况</h2>
      <div className="mt-4 grid gap-3">
        {fields.map(([label, value]) => (
          <div key={String(label)} className="flex items-center justify-between gap-3 text-sm">
            <span className="text-slate-500">{label}</span>
            <span className="font-semibold text-slate-900">{value}</span>
          </div>
        ))}
      </div>
    </section>
  );
}

function ChartPanel({ draft }: { draft: ResearchReportDraft }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white px-5 py-4">
      <h2 className="text-sm font-semibold text-slate-900">基础图表草稿</h2>
      {draft.chart_suggestions.length === 0 ? (
        <p className="mt-4 text-sm text-slate-400">暂无图表草稿</p>
      ) : (
        <div className="mt-4 space-y-3">
          {draft.chart_suggestions.map((chart) => (
            <div key={chart.chart_id} className="overflow-hidden rounded-lg border border-slate-100 bg-white">
              <ChartPreview draft={draft} chart={chart} />
              <div className="px-3 py-3">
                <div className="flex items-center justify-between gap-3">
                  <p className="text-sm font-medium text-slate-900">{chart.title}</p>
                  <Badge className="bg-blue-50 text-blue-700">{chart.chart_type}</Badge>
                </div>
                <p className="mt-2 text-xs leading-5 text-slate-500">{chart.description}</p>
                {chart.interpretation?.summary && <p className="mt-2 text-xs leading-5 text-slate-700">{chart.interpretation.summary}</p>}
                {chart.interpretation?.review_notes?.[0] && (
                  <p className="mt-2 rounded-md bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-700">{chart.interpretation.review_notes[0]}</p>
                )}
                <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                  <span>{chart.evidence_ids.length} 条证据</span>
                  <span>{chart.data_points.length} 个数据点</span>
                  {chart.asset_checksum && <span>{shortChecksum(chart.asset_checksum)}</span>}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function ChartPreview({ draft, chart }: { draft: ResearchReportDraft; chart: DraftChartSuggestion }) {
  const src = chartPreviewUrl(chart.preview_url ?? buildDraftChartSvgUrl(draft.task_id, draft.draft_id, chart.chart_id), chart);
  if (!src) {
    return <div className="flex aspect-[16/9] items-center justify-center bg-slate-50 text-xs text-slate-400">图表资产未生成</div>;
  }
  return (
    <div className="aspect-[16/9] bg-slate-50">
      <Image className="h-full w-full object-contain" src={src} alt={chart.title} width={960} height={540} unoptimized />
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

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block space-y-2">
      <span className="text-sm font-medium text-slate-700">{label}</span>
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

function summarizeDraft(draft: ResearchReportDraft | null, evidenceCount: number) {
  return {
    evidenceCount,
    readySections: draft?.sections.filter((section) => section.status === "ready").length ?? 0,
    needsEvidenceSections: draft?.sections.filter((section) => section.status === "needs_evidence").length ?? 0,
    chartCount: draft?.chart_suggestions.length ?? 0
  };
}

function readCoverageNumber(draft: ResearchReportDraft, key: string): number {
  const value = draft.coverage[key];
  return typeof value === "number" ? value : 0;
}

function draftTemplateLabel(draft: ResearchReportDraft): string {
  const name = draft.metadata.template_name;
  if (typeof name === "string" && name.trim()) {
    return name;
  }
  const key = draft.metadata.report_template;
  return isReportTemplateKey(key) ? reportTemplateLabel(key) : "默认模板";
}

function shortChecksum(value: string): string {
  return `${value.slice(0, 8)}...${value.slice(-6)}`;
}

function chartPreviewUrl(baseUrl: string, chart: DraftChartSuggestion): string {
  const version = chart.asset_checksum ?? chart.generated_at ?? chart.last_edited_at ?? String(chart.edit_revision ?? "");
  return version ? `${baseUrl}?v=${encodeURIComponent(version)}` : baseUrl;
}
