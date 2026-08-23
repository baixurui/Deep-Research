"use client";

import {
  Archive,
  CheckCircle2,
  Download,
  FileArchive,
  FileDown,
  FileJson2,
  FileText,
  History,
  Loader2,
  Network,
  PackageCheck,
  Presentation,
  ShieldCheck,
  XCircle
} from "lucide-react";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";
import { useState } from "react";

import { buildExportDownloadUrl, createReportExport, translateApiErrorMessage } from "../lib/api-client";
import { exportFormatLabel, exportStatusBadgeClass, exportStatusLabel, qualityReviewStatusBadgeClass, qualityReviewStatusLabel } from "../lib/status";
import type { ExportFormat, QualityReviewRunResult, ReportExport, ReportExportCreateResult, ResearchReportDraft } from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";

type ReportExportWorkbenchProps = {
  taskId: string;
  draft: ResearchReportDraft | null;
  qualityReviewResult: QualityReviewRunResult | null;
  initialResult: ReportExportCreateResult | null;
  initialHistory: ReportExport[];
  canExport: boolean;
};

type IncludeOption =
  | "include_citations"
  | "include_quality_review"
  | "include_human_review"
  | "include_evidence"
  | "include_sources"
  | "include_evidence_map"
  | "include_knowledge_graph";

const exportFormatOptions: Array<{ value: ExportFormat; label: string; icon: ReactNode }> = [
  { value: "docx_zip", label: "DOCX 发布包", icon: <FileText className="size-4" /> },
  { value: "pdf_zip", label: "PDF 发布包", icon: <FileDown className="size-4" /> },
  { value: "pptx_zip", label: "PPTX 汇报包", icon: <Presentation className="size-4" /> },
  { value: "markdown_zip", label: "Markdown ZIP", icon: <FileArchive className="size-4" /> }
];

const includeOptions: Array<{ key: IncludeOption; label: string; icon: ReactNode }> = [
  { key: "include_citations", label: "引用溯源", icon: <FileJson2 className="size-4" /> },
  { key: "include_quality_review", label: "质量门禁", icon: <ShieldCheck className="size-4" /> },
  { key: "include_human_review", label: "人审修订", icon: <CheckCircle2 className="size-4" /> },
  { key: "include_evidence", label: "证据快照", icon: <FileText className="size-4" /> },
  { key: "include_sources", label: "来源快照", icon: <Archive className="size-4" /> },
  { key: "include_evidence_map", label: "证据图谱", icon: <Network className="size-4" /> },
  { key: "include_knowledge_graph", label: "知识图谱", icon: <Network className="size-4" /> }
];

export function ReportExportWorkbench({ taskId, draft, qualityReviewResult, initialResult, initialHistory, canExport }: ReportExportWorkbenchProps) {
  const router = useRouter();
  const [result, setResult] = useState<ReportExportCreateResult | null>(initialResult);
  const [history, setHistory] = useState<ReportExport[]>(initialHistory);
  const [exportFormat, setExportFormat] = useState<ExportFormat>("docx_zip");
  const [requireQualityPassed, setRequireQualityPassed] = useState(true);
  const [includeValues, setIncludeValues] = useState<Record<IncludeOption, boolean>>({
    include_citations: true,
    include_quality_review: true,
    include_human_review: true,
    include_evidence: true,
    include_sources: true,
    include_evidence_map: true,
    include_knowledge_graph: true
  });
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const latestExport = result?.export ?? history[0] ?? null;
  const latestReview = qualityReviewResult?.review ?? null;
  const gateIsPassed = latestReview?.status === "passed";
  const downloadUrl = latestExport?.download_url ?? (latestExport ? buildExportDownloadUrl(taskId, latestExport.export_id) : null);
  const includedCount = latestExport?.included_artifacts.length ?? 0;

  async function submitExport() {
    if (!draft) {
      setErrorMessage("请先生成报告草稿，再创建版本导出包。");
      return;
    }
    if (!canExport) {
      setErrorMessage("共享工作区尚未就绪，暂不能创建版本导出包。");
      return;
    }

    setPending(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const nextResult = await createReportExport(taskId, draft.draft_id, {
        created_by: "local-user",
        export_format: exportFormat,
        require_quality_passed: requireQualityPassed,
        ...includeValues
      });
      setResult(nextResult);
      setHistory((current) => [nextResult.export, ...current.filter((item) => item.export_id !== nextResult.export.export_id)]);
      setMessage(`已创建 v${draft.version} ${exportFormatLabel(exportFormat)}。`);
      router.refresh();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "版本导出失败，请稍后重试。");
    } finally {
      setPending(false);
    }
  }

  function toggleInclude(key: IncludeOption, checked: boolean) {
    setIncludeValues((current) => ({ ...current, [key]: checked }));
  }

  return (
    <section className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-4">
        <Stat label="导出状态" value={latestExport ? exportStatusLabel(latestExport.status) : "未导出"} icon={<PackageCheck className="size-4" />} tone={latestExport?.status === "ready" ? "emerald" : "slate"} />
        <Stat label="质量门禁" value={latestReview ? qualityReviewStatusLabel(latestReview.status) : "未运行"} icon={gateIsPassed ? <ShieldCheck className="size-4" /> : <XCircle className="size-4" />} tone={gateIsPassed ? "emerald" : latestReview ? "red" : "slate"} />
        <Stat label="包大小" value={latestExport ? formatBytes(latestExport.package_size_bytes) : "-"} icon={<FileArchive className="size-4" />} tone="blue" />
        <Stat label="文件数" value={includedCount} icon={<FileJson2 className="size-4" />} tone="slate" />
      </section>

      <section className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">版本导出</h2>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              {latestReview && <Badge className={qualityReviewStatusBadgeClass(latestReview.status)}>质量门禁 {qualityReviewStatusLabel(latestReview.status)}</Badge>}
              {latestExport && <Badge className={exportStatusBadgeClass(latestExport.status)}>{exportStatusLabel(latestExport.status)}</Badge>}
              {latestExport && <Badge className="bg-slate-100 text-slate-600">{exportFormatLabel(latestExport.export_format)}</Badge>}
            </div>
          </div>
          {downloadUrl && latestExport?.status === "ready" && (
            <Button asChild variant="outline" className="gap-2">
              <a href={downloadUrl}>
                <Download className="size-4" />
                下载导出包
              </a>
            </Button>
          )}
        </div>

        <div className="grid gap-4 px-5 py-5 lg:grid-cols-[minmax(0,1fr)_220px]">
          <div className="space-y-3">
            <div className="grid gap-2 sm:grid-cols-2">
              {exportFormatOptions.map((option) => {
                const selected = exportFormat === option.value;
                return (
                  <button
                    key={option.value}
                    type="button"
                    className={`flex h-12 items-center justify-center gap-2 rounded-lg border px-3 text-sm font-medium ${
                      selected ? "border-blue-300 bg-blue-50 text-blue-800" : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                    }`}
                    aria-pressed={selected}
                    disabled={pending}
                    onClick={() => setExportFormat(option.value)}
                  >
                    {option.icon}
                    {option.label}
                  </button>
                );
              })}
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {includeOptions.map((option) => (
                <label key={option.key} className="flex h-12 items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3 text-sm text-slate-700">
                  <span className="flex min-w-0 items-center gap-2">
                    <span className="shrink-0 text-slate-500">{option.icon}</span>
                    <span className="truncate">{option.label}</span>
                  </span>
                  <input
                    type="checkbox"
                    className="size-4 rounded border-slate-300 text-blue-600"
                    checked={includeValues[option.key]}
                    disabled={pending}
                    onChange={(event) => toggleInclude(option.key, event.target.checked)}
                  />
                </label>
              ))}
              <label className="flex h-12 items-center justify-between gap-3 rounded-lg border border-blue-200 bg-blue-50 px-3 text-sm text-blue-800">
                <span className="flex min-w-0 items-center gap-2">
                  <ShieldCheck className="size-4 shrink-0" />
                  <span className="truncate">正式导出门禁</span>
                </span>
                <input
                  type="checkbox"
                  className="size-4 rounded border-blue-300 text-blue-600"
                  checked={requireQualityPassed}
                  disabled={pending}
                  onChange={(event) => setRequireQualityPassed(event.target.checked)}
                />
              </label>
            </div>
          </div>

          <Button className="h-12 gap-2 bg-blue-600 hover:bg-blue-700" disabled={pending || !draft || !canExport} onClick={submitExport}>
            {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : exportFormatIcon(exportFormat)}
            创建版本包
          </Button>
        </div>

        {(message || errorMessage || latestExport) && (
          <div className="mx-5 mb-5 space-y-3">
            {(message || errorMessage) && (
              <div
                className={`rounded-lg border px-4 py-3 text-sm ${
                  errorMessage ? "border-red-200 bg-red-50 text-red-700" : "border-emerald-200 bg-emerald-50 text-emerald-700"
                }`}
                role="status"
              >
                {errorMessage ?? message}
              </div>
            )}
            {latestExport && <ExportSummary exportRecord={latestExport} />}
          </div>
        )}
      </section>

      <ExportHistory taskId={taskId} history={history} />
    </section>
  );
}

function ExportSummary({ exportRecord }: { exportRecord: ReportExport }) {
  return (
    <section className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge className={exportStatusBadgeClass(exportRecord.status)}>{exportStatusLabel(exportRecord.status)}</Badge>
          <span className="font-mono text-xs text-slate-400">{exportRecord.export_id}</span>
        </div>
        <span className="text-xs text-slate-500">{formatBytes(exportRecord.package_size_bytes)}</span>
      </div>
      <div className="mt-4 grid gap-3 text-xs text-slate-500 sm:grid-cols-3">
        <Info label="草稿版本" value={`v${readManifestDraftVersion(exportRecord) ?? "-"}`} />
        <Info label="质量门禁" value={readQualityGateLabel(exportRecord)} />
        <Info label="校验值" value={shortChecksum(exportRecord.package_checksum)} />
      </div>
      {exportRecord.included_artifacts.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-2">
          {exportRecord.included_artifacts.map((artifact) => (
            <Badge key={String(artifact.path)} className="bg-white text-slate-600">
              {String(artifact.path)}
            </Badge>
          ))}
        </div>
      )}
    </section>
  );
}

function ExportHistory({ taskId, history }: { taskId: string; history: ReportExport[] }) {
  if (history.length === 0) {
    return <section className="rounded-lg border border-dashed border-slate-200 bg-white px-5 py-10 text-center text-sm text-slate-400">暂无版本导出记录</section>;
  }

  return (
    <section className="overflow-hidden rounded-lg border border-slate-200 bg-white">
      <div className="flex items-center gap-2 border-b border-slate-100 px-5 py-4">
        <History className="size-4 text-slate-500" />
        <h2 className="text-sm font-semibold text-slate-900">导出历史</h2>
      </div>
      <div className="divide-y divide-slate-100">
        {history.map((exportRecord) => {
          const href = exportRecord.download_url ?? buildExportDownloadUrl(taskId, exportRecord.export_id);
          return (
            <article key={exportRecord.export_id} className="px-5 py-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className={exportStatusBadgeClass(exportRecord.status)}>{exportStatusLabel(exportRecord.status)}</Badge>
                  <span className="font-mono text-xs text-slate-400">{exportRecord.export_id}</span>
                </div>
                {exportRecord.status === "ready" && (
                  <a className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700 hover:text-blue-800" href={href}>
                    <Download className="size-3.5" />
                    下载
                  </a>
                )}
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                <span>{new Date(exportRecord.created_at).toLocaleString("zh-CN")}</span>
                <span>{formatBytes(exportRecord.package_size_bytes)}</span>
                <span>{exportRecord.included_artifacts.length} 个文件</span>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

function Stat({
  label,
  value,
  tone = "slate",
  icon
}: {
  label: string;
  value: number | string;
  tone?: "slate" | "emerald" | "red" | "blue";
  icon: ReactNode;
}) {
  const colorClass = {
    slate: "text-slate-900",
    emerald: "text-emerald-700",
    red: "text-red-700",
    blue: "text-blue-700"
  }[tone];

  return (
    <div className="rounded-lg border border-slate-200 bg-white px-5 py-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-xs font-semibold uppercase text-slate-400">{label}</p>
        <span className={colorClass}>{icon}</span>
      </div>
      <p className={`mt-2 text-2xl font-semibold ${colorClass}`}>{value}</p>
    </div>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-slate-400">{label}</p>
      <p className="mt-1 break-all text-slate-700">{value}</p>
    </div>
  );
}

function exportFormatIcon(format: ExportFormat): ReactNode {
  if (format === "docx_zip") {
    return <FileText className="size-4" />;
  }
  if (format === "pdf_zip") {
    return <FileDown className="size-4" />;
  }
  if (format === "pptx_zip") {
    return <Presentation className="size-4" />;
  }
  return <FileArchive className="size-4" />;
}

function formatBytes(value: number): string {
  if (value < 1024) {
    return `${value} B`;
  }
  if (value < 1024 * 1024) {
    return `${(value / 1024).toFixed(1)} KB`;
  }
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

function shortChecksum(value: string | null): string {
  return value ? `${value.slice(0, 12)}...${value.slice(-8)}` : "-";
}

function readManifestDraftVersion(exportRecord: ReportExport): number | null {
  const draft = readObject(exportRecord.manifest.draft);
  const version = draft?.version;
  return typeof version === "number" ? version : null;
}

function readQualityGateLabel(exportRecord: ReportExport): string {
  const gate = readObject(exportRecord.manifest.quality_gate);
  if (!gate) {
    return "-";
  }
  const status = typeof gate.status === "string" ? gate.status : null;
  const score = typeof gate.score === "number" ? gate.score : null;
  if (!status) {
    return "未绑定";
  }
  return score === null ? status : `${status} / ${score}`;
}

function readObject(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Record<string, unknown>) : null;
}
