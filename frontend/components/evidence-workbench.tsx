"use client";

import { BarChart3, Database, Filter, Loader2, RefreshCw, SearchCheck, Table2 } from "lucide-react";
import { useRouter } from "next/navigation";
import type { ReactNode, SelectHTMLAttributes } from "react";
import { useMemo, useState } from "react";

import { extractEvidence, translateApiErrorMessage } from "../lib/api-client";
import { evidenceStatusBadgeClass, evidenceStatusLabel, evidenceTypeLabel, sourceStatusLabel } from "../lib/status";
import type { EvidenceStatus, ResearchEvidence, ResearchSource } from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Input } from "./ui/input";

type EvidenceWorkbenchProps = {
  taskId: string;
  canExtract: boolean;
  initialEvidence: ResearchEvidence[];
  sources: ResearchSource[];
};

const evidenceStatuses: EvidenceStatus[] = ["extracted", "needs_review", "approved", "rejected"];

export function EvidenceWorkbench({ taskId, canExtract, initialEvidence, sources }: EvidenceWorkbenchProps) {
  const router = useRouter();
  const [evidence, setEvidence] = useState<ResearchEvidence[]>(initialEvidence);
  const [pending, setPending] = useState(false);
  const [force, setForce] = useState(false);
  const [extractionSourceId, setExtractionSourceId] = useState("all");
  const [sourceFilter, setSourceFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState<EvidenceStatus | "all">("all");
  const [subjectFilter, setSubjectFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const readySources = useMemo(() => sources.filter((source) => source.status === "ready"), [sources]);
  const sourceMap = useMemo(() => new Map(sources.map((source) => [source.source_id, source])), [sources]);
  const subjects = useMemo(() => Array.from(new Set(evidence.map((item) => item.subject))).sort((left, right) => left.localeCompare(right, "zh-CN")), [evidence]);
  const stats = useMemo(() => summarizeEvidence(evidence), [evidence]);
  const filteredEvidence = useMemo(
    () => filterEvidence(evidence, { sourceFilter, statusFilter, subjectFilter, query }),
    [evidence, query, sourceFilter, statusFilter, subjectFilter]
  );

  async function runExtraction() {
    if (!canExtract || readySources.length === 0) {
      setErrorMessage("请先接入至少 1 条可用来源。");
      return;
    }

    setPending(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const result = await extractEvidence(taskId, {
        source_ids: extractionSourceId === "all" ? null : [extractionSourceId],
        force,
        created_by: "local-user"
      });
      setEvidence(result.evidence);
      setMessage(
        `证据抽取完成：新增 ${result.created_count} 条，跳过 ${result.skipped_count} 条，当前共 ${result.evidence_count} 条。`
      );
      router.refresh();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "证据抽取失败，请稍后重试。");
    } finally {
      setPending(false);
    }
  }

  function resetFilters() {
    setSourceFilter("all");
    setStatusFilter("all");
    setSubjectFilter("all");
    setQuery("");
  }

  return (
    <div className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-4">
        <Stat label="证据总数" value={stats.total} icon={<Database className="size-4" />} />
        <Stat label="指标数据" value={stats.metrics} tone="blue" icon={<BarChart3 className="size-4" />} />
        <Stat label="表格证据" value={stats.tableRows} tone="emerald" icon={<Table2 className="size-4" />} />
        <Stat label="平均可信度" value={stats.averageConfidence} suffix="%" tone="amber" icon={<SearchCheck className="size-4" />} />
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">证据池</h2>
            <p className="mt-1 text-xs text-slate-500">从已解析来源抽取可复用的事实、指标和表格行。</p>
          </div>
          <Badge className="bg-slate-100 text-slate-600">{readySources.length} 条可用来源</Badge>
        </div>

        <div className="grid gap-4 px-5 py-5 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
          <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_160px]">
            <Field label="抽取范围">
              <Select value={extractionSourceId} onChange={(event) => setExtractionSourceId(event.target.value)} disabled={pending || readySources.length === 0}>
                <option value="all">全部可用来源</option>
                {readySources.map((source) => (
                  <option key={source.source_id} value={source.source_id}>
                    {source.source_name}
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
              重新抽取
            </label>
          </div>
          <Button className="gap-2 bg-indigo-600 hover:bg-indigo-700" disabled={pending || !canExtract || readySources.length === 0} onClick={runExtraction}>
            {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : force ? <RefreshCw className="size-4" /> : <SearchCheck className="size-4" />}
            抽取证据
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

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div className="flex items-center gap-2">
            <Filter className="size-4 text-slate-400" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-slate-900">证据表</h2>
          </div>
          <Button type="button" variant="outline" size="sm" onClick={resetFilters}>
            重置筛选
          </Button>
        </div>

        <div className="grid gap-3 border-b border-slate-100 bg-slate-50 px-5 py-4 md:grid-cols-4">
          <Field label="来源">
            <Select value={sourceFilter} onChange={(event) => setSourceFilter(event.target.value)}>
              <option value="all">全部来源</option>
              {sources.map((source) => (
                <option key={source.source_id} value={source.source_id}>
                  {source.source_name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="状态">
            <Select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as EvidenceStatus | "all")}>
              <option value="all">全部状态</option>
              {evidenceStatuses.map((status) => (
                <option key={status} value={status}>
                  {evidenceStatusLabel(status)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="主题">
            <Select value={subjectFilter} onChange={(event) => setSubjectFilter(event.target.value)}>
              <option value="all">全部主题</option>
              {subjects.map((subject) => (
                <option key={subject} value={subject}>
                  {subject}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="搜索">
            <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="关键词" />
          </Field>
        </div>

        <EvidenceTable evidence={filteredEvidence} sourceMap={sourceMap} totalCount={evidence.length} />
      </section>
    </div>
  );
}

function EvidenceTable({
  evidence,
  sourceMap,
  totalCount
}: {
  evidence: ResearchEvidence[];
  sourceMap: Map<string, ResearchSource>;
  totalCount: number;
}) {
  if (totalCount === 0) {
    return <div className="px-5 py-10 text-center text-sm text-slate-400">暂无证据</div>;
  }

  if (evidence.length === 0) {
    return <div className="px-5 py-10 text-center text-sm text-slate-400">当前筛选下暂无证据</div>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[980px] border-collapse text-left text-sm">
        <thead className="bg-white text-xs uppercase tracking-wider text-slate-400">
          <tr>
            <th className="px-5 py-3 font-semibold">证据</th>
            <th className="px-4 py-3 font-semibold">主题</th>
            <th className="px-4 py-3 font-semibold">值</th>
            <th className="px-4 py-3 font-semibold">来源</th>
            <th className="px-4 py-3 font-semibold">可信度</th>
            <th className="px-4 py-3 font-semibold">状态</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {evidence.map((item) => {
            const source = sourceMap.get(item.source_id);
            return (
              <tr key={item.evidence_id} className="align-top">
                <td className="max-w-[420px] px-5 py-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge className="bg-slate-100 text-slate-600">{evidenceTypeLabel(item.evidence_type)}</Badge>
                    {item.time_range && <span className="text-xs text-slate-400">{item.time_range}</span>}
                    {item.region && <span className="text-xs text-slate-400">{item.region}</span>}
                  </div>
                  <p className="mt-2 break-words text-sm leading-6 text-slate-800">{item.quote || item.evidence_text}</p>
                </td>
                <td className="px-4 py-4 text-slate-700">{item.subject}</td>
                <td className="px-4 py-4 text-slate-600">
                  <p className="font-medium text-slate-800">{item.value_text ?? "-"}</p>
                  {item.metric_name && <p className="mt-1 text-xs text-slate-400">{item.metric_name}</p>}
                </td>
                <td className="max-w-[220px] px-4 py-4 text-slate-600">
                  <p className="font-medium text-slate-800">{source?.source_name ?? "未知来源"}</p>
                  {source && <p className="mt-1 text-xs text-slate-400">{sourceStatusLabel(source.status)}</p>}
                  {item.source_location && <p className="mt-1 text-xs text-slate-400">{item.source_location}</p>}
                </td>
                <td className="px-4 py-4">
                  <div className="flex items-center gap-2">
                    <div className="h-2 w-20 overflow-hidden rounded-full bg-slate-100">
                      <div className="h-full rounded-full bg-indigo-500" style={{ width: `${item.confidence_score}%` }} />
                    </div>
                    <span className="text-xs font-medium text-slate-600">{item.confidence_score}%</span>
                  </div>
                </td>
                <td className="px-4 py-4">
                  <Badge className={evidenceStatusBadgeClass(item.status)}>{evidenceStatusLabel(item.status)}</Badge>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Stat({
  label,
  value,
  suffix,
  tone = "slate",
  icon
}: {
  label: string;
  value: number;
  suffix?: string;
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
    <div className="rounded-xl border border-slate-200 bg-white px-5 py-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">{label}</p>
        <span className={colorClass}>{icon}</span>
      </div>
      <p className={`mt-2 text-2xl font-semibold ${colorClass}`}>
        {value}
        {suffix}
      </p>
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

function summarizeEvidence(evidence: ResearchEvidence[]) {
  const totalConfidence = evidence.reduce((sum, item) => sum + item.confidence_score, 0);
  return {
    total: evidence.length,
    metrics: evidence.filter((item) => item.evidence_type === "metric").length,
    tableRows: evidence.filter((item) => item.evidence_type === "table_row").length,
    averageConfidence: evidence.length > 0 ? Math.round(totalConfidence / evidence.length) : 0
  };
}

function filterEvidence(
  evidence: ResearchEvidence[],
  filters: { sourceFilter: string; statusFilter: EvidenceStatus | "all"; subjectFilter: string; query: string }
) {
  const normalizedQuery = filters.query.trim().toLowerCase();
  return evidence.filter((item) => {
    if (filters.sourceFilter !== "all" && item.source_id !== filters.sourceFilter) {
      return false;
    }
    if (filters.statusFilter !== "all" && item.status !== filters.statusFilter) {
      return false;
    }
    if (filters.subjectFilter !== "all" && item.subject !== filters.subjectFilter) {
      return false;
    }
    if (!normalizedQuery) {
      return true;
    }
    return [item.subject, item.evidence_text, item.quote, item.metric_name, item.value_text, item.region, item.time_range]
      .filter((value): value is string => typeof value === "string")
      .some((value) => value.toLowerCase().includes(normalizedQuery));
  });
}
