"use client";

import { CheckSquare, Globe2, Loader2, Search, Sparkles, Square, WandSparkles } from "lucide-react";
import type { FormEvent } from "react";
import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { discoverSources, importDiscoveredSources, translateApiErrorMessage } from "../lib/api-client";
import {
  licenseStatusLabel,
  sourceDiscoveryCandidateStatusBadgeClass,
  sourceDiscoveryCandidateStatusLabel,
  sourceTierLabel
} from "../lib/status";
import type { ResearchSource, SourceDiscoveryCandidate, SourceDiscoveryRun, SourceDiscoverySuggestion } from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Textarea } from "./ui/textarea";

type SourceDiscoveryWorkbenchProps = {
  taskId: string;
  canDiscover: boolean;
  initialCandidates: SourceDiscoveryCandidate[];
  initialRuns: SourceDiscoveryRun[];
  discoverySuggestion: SourceDiscoverySuggestion | null;
  onSourcesImported: (sources: ResearchSource[]) => void;
};

type CandidateTemplateMetadata = {
  key?: string;
  name?: string;
  version?: string;
  recommended_subjects: string[];
  matched_subjects: string[];
  matched_terms: string[];
};

type CandidateQualityMetadata = {
  label?: string;
  recommendation?: string;
  import_policy?: "recommended" | "manual_review" | "not_importable";
  default_selected?: boolean;
  signals: string[];
  penalties: string[];
  template?: CandidateTemplateMetadata | null;
  template_relevance_score?: number;
  matched_template_subjects: string[];
  matched_template_terms: string[];
  original_rank?: number;
  reranked_rank?: number;
};

const freshnessOptions = [
  { value: "noLimit", label: "不限时间" },
  { value: "oneYear", label: "一年内" },
  { value: "oneMonth", label: "一月内" },
  { value: "oneWeek", label: "一周内" },
  { value: "oneDay", label: "一天内" }
] as const;

export function SourceDiscoveryWorkbench({
  taskId,
  canDiscover,
  initialCandidates,
  initialRuns,
  discoverySuggestion,
  onSourcesImported
}: SourceDiscoveryWorkbenchProps) {
  const router = useRouter();
  const [query, setQuery] = useState(discoverySuggestion?.suggested_query ?? "");
  const [candidates, setCandidates] = useState<SourceDiscoveryCandidate[]>(initialCandidates);
  const [runs, setRuns] = useState<SourceDiscoveryRun[]>(initialRuns);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(() => new Set(defaultSelectedCandidates(initialCandidates).map((candidate) => candidate.candidate_id)));
  const [pendingDiscover, setPendingDiscover] = useState(false);
  const [pendingImport, setPendingImport] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const selectable = useMemo(() => selectableCandidates(candidates), [candidates]);
  const selectedCandidates = selectable.filter((candidate) => selectedIds.has(candidate.candidate_id));
  const latestRun = runs[0] ?? null;
  const recommendedSubjects = discoverySuggestion?.recommended_subjects ?? [];
  const sourcePriorities = discoverySuggestion?.source_priorities ?? [];

  async function submitDiscovery(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    const submittedQuery = query.trim();
    if (!submittedQuery) {
      setErrorMessage("请输入搜索词。");
      return;
    }

    setPendingDiscover(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const result = await discoverSources(taskId, {
        query: submittedQuery,
        freshness: readFreshness(formData),
        count: readCount(formData),
        summary: formData.get("summary") === "on",
        created_by: "local-user"
      });
      setRuns((current) => [result.run, ...current.filter((run) => run.run_id !== result.run.run_id)]);
      setCandidates((current) => mergeCandidates(current, result.candidates));
      const defaultSelected = defaultSelectedCandidates(result.candidates);
      const manualReviewCount = selectableCandidates(result.candidates).length - defaultSelected.length;
      setSelectedIds(new Set(defaultSelected.map((candidate) => candidate.candidate_id)));
      setMessage(`已发现 ${result.candidates.length} 个候选来源，已默认勾选 ${defaultSelected.length} 个推荐来源，${manualReviewCount} 个候选需人工确认后导入。`);
      router.refresh();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "资料发现失败，请稍后重试。");
    } finally {
      setPendingDiscover(false);
    }
  }

  async function importSelected() {
    if (selectedCandidates.length === 0) {
      setErrorMessage("请至少选择 1 个候选来源。");
      return;
    }

    setPendingImport(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const result = await importDiscoveredSources(taskId, {
        candidates: selectedCandidates.map((candidate) => ({
          candidate_id: candidate.candidate_id,
          source_type: "url",
          license_status: candidate.license_status_hint,
          tier: candidate.source_tier_hint,
          quality_confirmed: needsQualityConfirmation(candidate)
        })),
        created_by: "local-user"
      });
      setCandidates((current) => mergeCandidates(current, result.candidates));
      setSelectedIds(new Set());
      onSourcesImported(result.results.map((item) => item.source));
      setMessage(`已导入 ${result.imported_count} 个来源，重复 ${result.duplicate_count} 个，失败 ${result.failed_count} 个。`);
      router.refresh();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "候选来源导入失败，请稍后重试。");
    } finally {
      setPendingImport(false);
    }
  }

  function toggleCandidate(candidateId: string) {
    setSelectedIds((current) => {
      const next = new Set(current);
      if (next.has(candidateId)) {
        next.delete(candidateId);
      } else {
        next.add(candidateId);
      }
      return next;
    });
  }

  function toggleAll() {
    setSelectedIds((current) => {
      if (current.size === selectable.length) {
        return new Set();
      }
      return new Set(selectable.map((candidate) => candidate.candidate_id));
    });
  }

  const busy = pendingDiscover || pendingImport;

  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">博查资料发现</h2>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Badge className="bg-indigo-50 text-indigo-700">候选 {candidates.length}</Badge>
            {discoverySuggestion && <Badge className="bg-cyan-50 text-cyan-700">{discoverySuggestion.template_name}</Badge>}
            {latestRun && <Badge className="bg-slate-100 text-slate-600">最近 {new Date(latestRun.created_at).toLocaleString("zh-CN")}</Badge>}
          </div>
        </div>
        <Button type="button" variant="outline" className="gap-2" disabled={busy || selectable.length === 0} onClick={toggleAll}>
          {selectedIds.size === selectable.length && selectable.length > 0 ? <CheckSquare className="size-4" /> : <Square className="size-4" />}
          全选
        </Button>
      </div>

      <div className="grid gap-5 px-5 py-5 xl:grid-cols-[minmax(0,360px)_1fr]">
        <form className="space-y-4" onSubmit={submitDiscovery}>
          {discoverySuggestion && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-medium text-slate-500">模板主题</span>
                {recommendedSubjects.slice(0, 7).map((subject) => (
                  <Badge key={subject} className="bg-slate-100 text-slate-600">
                    {subject}
                  </Badge>
                ))}
              </div>
              {sourcePriorities.length > 0 && (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-medium text-slate-500">优先来源</span>
                  {sourcePriorities.slice(0, 3).map((priority) => (
                    <Badge key={priority} className="bg-emerald-50 text-emerald-700">
                      {priority}
                    </Badge>
                  ))}
                </div>
              )}
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="max-w-full gap-2"
                disabled={busy || !canDiscover}
                onClick={() => setQuery(discoverySuggestion.suggested_query)}
              >
                <Sparkles className="size-4 shrink-0" />
                使用模板建议词
              </Button>
            </div>
          )}
          <label className="block space-y-2">
            <span className="text-sm font-medium text-slate-700">搜索词</span>
            <Textarea
              name="query"
              rows={4}
              placeholder={discoverySuggestion?.suggested_query ?? "例：新能源汽车 2025 市场规模 政策 竞争格局"}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              required
              disabled={busy || !canDiscover}
            />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block space-y-2">
              <span className="text-sm font-medium text-slate-700">时间范围</span>
              <select
                name="freshness"
                defaultValue="noLimit"
                disabled={busy || !canDiscover}
                className="flex h-10 w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-sm text-slate-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {freshnessOptions.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="block space-y-2">
              <span className="text-sm font-medium text-slate-700">数量</span>
              <Input name="count" type="number" min={1} max={20} defaultValue={10} disabled={busy || !canDiscover} />
            </label>
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input name="summary" type="checkbox" defaultChecked className="size-4 rounded border-slate-300 text-indigo-600" disabled={busy || !canDiscover} />
            返回搜索摘要
          </label>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" className="gap-2 bg-indigo-600 hover:bg-indigo-700" disabled={busy || !canDiscover}>
              {pendingDiscover ? <Loader2 className="size-4 animate-spin" /> : <Search className="size-4" />}
              发现资料
            </Button>
            <Button type="button" variant="outline" className="gap-2" disabled={busy || selectedCandidates.length === 0} onClick={importSelected}>
              {pendingImport ? <Loader2 className="size-4 animate-spin" /> : <WandSparkles className="size-4" />}
              导入选中
            </Button>
          </div>
          {!canDiscover && <p className="text-sm text-amber-700">研究计划确认且共享工作区就绪后才能联网发现资料。</p>}
          {(message || errorMessage) && (
            <div className={`rounded-lg border px-4 py-3 text-sm ${errorMessage ? "border-red-200 bg-red-50 text-red-700" : "border-emerald-200 bg-emerald-50 text-emerald-700"}`} role="status">
              {errorMessage ?? message}
            </div>
          )}
        </form>

        <CandidateList candidates={candidates} selectedIds={selectedIds} busy={busy} onToggle={toggleCandidate} />
      </div>
    </section>
  );
}

function CandidateList({
  candidates,
  selectedIds,
  busy,
  onToggle
}: {
  candidates: SourceDiscoveryCandidate[];
  selectedIds: Set<string>;
  busy: boolean;
  onToggle: (candidateId: string) => void;
}) {
  if (candidates.length === 0) {
    return <div className="rounded-lg border border-dashed border-slate-200 px-5 py-12 text-center text-sm text-slate-400">暂无发现候选来源</div>;
  }

  return (
    <div className="overflow-hidden rounded-lg border border-slate-200">
      <div className="divide-y divide-slate-100">
        {candidates.map((candidate) => {
          const selectable = isSelectable(candidate);
          const checked = selectedIds.has(candidate.candidate_id);
          const quality = readCandidateQuality(candidate);
          const importPolicy = candidateImportPolicy(candidate);
          const matchedTemplateSubjects = readMatchedTemplateSubjects(quality);
          return (
            <article key={candidate.candidate_id} className="grid gap-3 px-4 py-4 sm:grid-cols-[32px_minmax(0,1fr)]">
              <button
                type="button"
                className="mt-1 inline-flex size-8 items-center justify-center rounded-md border border-slate-200 text-slate-500 disabled:cursor-not-allowed disabled:opacity-40"
                disabled={busy || !selectable}
                onClick={() => onToggle(candidate.candidate_id)}
                aria-label={checked ? "取消选择候选来源" : "选择候选来源"}
              >
                {checked ? <CheckSquare className="size-4" /> : <Square className="size-4" />}
              </button>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className={sourceDiscoveryCandidateStatusBadgeClass(candidate.status)}>{sourceDiscoveryCandidateStatusLabel(candidate.status)}</Badge>
                  <Badge className="bg-slate-100 text-slate-600">{sourceTierLabel(candidate.source_tier_hint)}</Badge>
                  <Badge className="bg-slate-100 text-slate-600">{licenseStatusLabel(candidate.license_status_hint)}</Badge>
                  {quality?.label && <Badge className="bg-emerald-50 text-emerald-700">{quality.label}</Badge>}
                  {importPolicy === "recommended" && <Badge className="bg-blue-50 text-blue-700">默认推荐</Badge>}
                  {importPolicy === "manual_review" && <Badge className="bg-amber-50 text-amber-700">需人工确认</Badge>}
                  {typeof quality?.template_relevance_score === "number" && quality.template_relevance_score > 0 && (
                    <Badge className="bg-cyan-50 text-cyan-700">模板匹配 +{quality.template_relevance_score}</Badge>
                  )}
                  {matchedTemplateSubjects.slice(0, 2).map((subject) => (
                    <Badge key={subject} className="bg-slate-100 text-slate-600">
                      {subject}
                    </Badge>
                  ))}
                  <span className="text-xs text-slate-400">评分 {candidate.score}</span>
                  {typeof quality?.original_rank === "number" && quality.original_rank !== candidate.rank && (
                    <span className="text-xs text-slate-400">原始排名 {quality.original_rank}</span>
                  )}
                </div>
                <h3 className="mt-2 truncate text-sm font-semibold text-slate-900">{candidate.title}</h3>
                <a className="mt-1 flex items-center gap-1 truncate text-xs text-indigo-600 underline" href={candidate.url} target="_blank" rel="noreferrer">
                  <Globe2 className="size-3.5 shrink-0" />
                  {candidate.url}
                </a>
                {candidate.site_name && <p className="mt-1 text-xs text-slate-500">{candidate.site_name}</p>}
                {(candidate.summary || candidate.snippet) && <p className="mt-2 line-clamp-2 text-xs leading-5 text-slate-600">{candidate.summary || candidate.snippet}</p>}
                {quality && (quality.signals.length > 0 || quality.penalties.length > 0 || quality.recommendation) && (
                  <div className="mt-2 space-y-1 text-xs leading-5">
                    {quality.signals.length > 0 && <p className="text-emerald-700">{quality.signals.slice(0, 2).join(" · ")}</p>}
                    {quality.penalties.length > 0 && <p className="text-amber-700">{quality.penalties.slice(0, 2).join(" · ")}</p>}
                    {quality.recommendation && <p className="text-slate-500">{quality.recommendation}</p>}
                  </div>
                )}
                {candidate.import_error && <p className="mt-2 text-xs leading-5 text-red-600">{translateApiErrorMessage(candidate.import_error)}</p>}
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}

function selectableCandidates(candidates: SourceDiscoveryCandidate[]): SourceDiscoveryCandidate[] {
  return candidates.filter(isSelectable);
}

function isSelectable(candidate: SourceDiscoveryCandidate): boolean {
  return candidate.status === "candidate" || candidate.status === "failed";
}

function defaultSelectedCandidates(candidates: SourceDiscoveryCandidate[]): SourceDiscoveryCandidate[] {
  return selectableCandidates(candidates).filter(shouldDefaultSelectCandidate);
}

function needsQualityConfirmation(candidate: SourceDiscoveryCandidate): boolean {
  return candidateImportPolicy(candidate) === "manual_review";
}

function shouldDefaultSelectCandidate(candidate: SourceDiscoveryCandidate): boolean {
  const defaultSelected = readCandidateQuality(candidate)?.default_selected;
  if (typeof defaultSelected === "boolean") {
    return defaultSelected;
  }
  return candidateImportPolicy(candidate) === "recommended";
}

function candidateImportPolicy(candidate: SourceDiscoveryCandidate): CandidateQualityMetadata["import_policy"] {
  const qualityPolicy = readCandidateQuality(candidate)?.import_policy;
  if (qualityPolicy) {
    return qualityPolicy;
  }
  if (!isSelectable(candidate)) {
    return "not_importable";
  }
  return candidate.source_tier_hint === "tier_3" || candidate.source_tier_hint === "tier_4" ? "manual_review" : "recommended";
}

function readCandidateQuality(candidate: SourceDiscoveryCandidate): CandidateQualityMetadata | null {
  const quality = candidate.metadata.quality;
  if (!isRecord(quality)) {
    return null;
  }
  return {
    label: readOptionalString(quality.label),
    recommendation: readOptionalString(quality.recommendation),
    import_policy: readImportPolicy(quality.import_policy),
    default_selected: readOptionalBoolean(quality.default_selected),
    signals: readStringArray(quality.signals),
    penalties: readStringArray(quality.penalties),
    template: readCandidateTemplateMetadata(quality.template),
    template_relevance_score: readOptionalNumber(quality.template_relevance_score),
    matched_template_subjects: readStringArray(quality.matched_template_subjects),
    matched_template_terms: readStringArray(quality.matched_template_terms),
    original_rank: readOptionalNumber(quality.original_rank),
    reranked_rank: readOptionalNumber(quality.reranked_rank)
  };
}

function readMatchedTemplateSubjects(quality: CandidateQualityMetadata | null): string[] {
  if (!quality) {
    return [];
  }
  return quality.matched_template_subjects.length > 0 ? quality.matched_template_subjects : (quality.template?.matched_subjects ?? []);
}

function readCandidateTemplateMetadata(value: unknown): CandidateTemplateMetadata | null {
  if (!isRecord(value)) {
    return null;
  }
  return {
    key: readOptionalString(value.key),
    name: readOptionalString(value.name),
    version: readOptionalString(value.version),
    recommended_subjects: readStringArray(value.recommended_subjects),
    matched_subjects: readStringArray(value.matched_subjects),
    matched_terms: readStringArray(value.matched_terms)
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readOptionalString(value: unknown): string | undefined {
  return typeof value === "string" && value.trim() ? value : undefined;
}

function readOptionalNumber(value: unknown): number | undefined {
  return typeof value === "number" && Number.isFinite(value) ? value : undefined;
}

function readOptionalBoolean(value: unknown): boolean | undefined {
  return typeof value === "boolean" ? value : undefined;
}

function readImportPolicy(value: unknown): CandidateQualityMetadata["import_policy"] | undefined {
  if (value === "recommended" || value === "manual_review" || value === "not_importable") {
    return value;
  }
  return undefined;
}

function readStringArray(value: unknown): string[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value.filter((item): item is string => typeof item === "string" && item.trim().length > 0);
}

function mergeCandidates(current: SourceDiscoveryCandidate[], incoming: SourceDiscoveryCandidate[]): SourceDiscoveryCandidate[] {
  const candidateMap = new Map(current.map((candidate) => [candidate.candidate_id, candidate]));
  for (const candidate of incoming) {
    candidateMap.set(candidate.candidate_id, candidate);
  }
  return Array.from(candidateMap.values()).sort((left, right) => {
    const timeDiff = Date.parse(right.created_at) - Date.parse(left.created_at);
    return timeDiff === 0 ? left.rank - right.rank : timeDiff;
  });
}

function readString(formData: FormData, key: string): string {
  const value = formData.get(key);
  return typeof value === "string" ? value.trim() : "";
}

function readFreshness(formData: FormData) {
  const value = readString(formData, "freshness");
  return value && value !== "noLimit" ? (value as "oneDay" | "oneWeek" | "oneMonth" | "oneYear") : "noLimit";
}

function readCount(formData: FormData): number {
  const value = Number(readString(formData, "count"));
  if (!Number.isFinite(value)) {
    return 10;
  }
  return Math.max(1, Math.min(20, Math.floor(value)));
}
