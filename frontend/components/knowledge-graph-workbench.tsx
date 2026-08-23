"use client";

import { AlertTriangle, GitBranch, Loader2, RefreshCw, Search, Sparkles, Table2 } from "lucide-react";
import type { ReactNode } from "react";
import { useEffect, useMemo, useState } from "react";

import {
  getKnowledgeGraphForDraft,
  rebuildKnowledgeGraphForDraft,
  translateApiErrorMessage
} from "../lib/api-client";
import { EVIDENCE_MAP_REFRESH_EVENT } from "../lib/client-events";
import type { KnowledgeGraphRead, KnowledgeGraphTriple } from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Input } from "./ui/input";

type KnowledgeGraphWorkbenchProps = {
  taskId: string;
  initialGraph: KnowledgeGraphRead | null;
  layout?: "embedded" | "full";
};

type TripleFocus = "all" | "support" | "entity" | "chart" | "context" | "risk";

const focusOptions: Array<{ key: TripleFocus; label: string; icon: ReactNode }> = [
  { key: "all", label: "全部", icon: <Table2 className="size-4" /> },
  { key: "support", label: "证据链", icon: <GitBranch className="size-4" /> },
  { key: "entity", label: "实体", icon: <Sparkles className="size-4" /> },
  { key: "chart", label: "图表", icon: <Table2 className="size-4" /> },
  { key: "context", label: "上下文", icon: <Search className="size-4" /> },
  { key: "risk", label: "风险", icon: <AlertTriangle className="size-4" /> }
];

const contextNodeTypes = new Set(["task", "draft", "industry", "region", "time_range", "goal", "audience", "scope", "template"]);
const entityNodeTypes = new Set(["entity", "company", "organization", "policy", "product", "indicator", "event", "concept"]);
const riskStatuses = new Set(["weak_support", "missing_evidence", "source_unavailable", "untraced"]);
const supportPredicates = new Set(["section_claim", "claim_evidence", "claim_gap", "evidence_source"]);

export function KnowledgeGraphWorkbench({ taskId, initialGraph, layout = "embedded" }: KnowledgeGraphWorkbenchProps) {
  const [graph, setGraph] = useState<KnowledgeGraphRead | null>(initialGraph);
  const [focus, setFocus] = useState<TripleFocus>("all");
  const [query, setQuery] = useState("");
  const [force, setForce] = useState(false);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [selectedTripleId, setSelectedTripleId] = useState<string | null>(firstTripleId(initialGraph));

  useEffect(() => {
    setGraph(initialGraph);
    setSelectedTripleId(firstTripleId(initialGraph));
    setMessage(null);
    setErrorMessage(null);
  }, [initialGraph]);

  useEffect(() => {
    if (!graph?.draft_id) {
      return;
    }
    const draftId = graph.draft_id;

    function handleRefresh(event: Event) {
      const detail = event instanceof CustomEvent ? event.detail : null;
      if (isRefreshDetail(detail) && (detail.taskId !== taskId || detail.draftId !== draftId)) {
        return;
      }
      void refreshGraph();
    }

    window.addEventListener(EVIDENCE_MAP_REFRESH_EVENT, handleRefresh);
    return () => window.removeEventListener(EVIDENCE_MAP_REFRESH_EVENT, handleRefresh);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [graph?.draft_id, taskId]);

  const triples = useMemo(() => graphTriples(graph), [graph]);
  const visibleTriples = useMemo(() => buildVisibleTriples(triples, focus, query), [focus, query, triples]);
  const selectedTriple = visibleTriples.find((triple) => triple.triple_id === selectedTripleId) ?? visibleTriples[0] ?? null;
  const riskCount = graph ? graph.summary.weak_support_count + graph.summary.missing_evidence_count + graph.summary.source_unavailable_count + graph.summary.untraced_edge_count : 0;

  async function refreshGraph() {
    if (!graph) {
      return;
    }
    setPending(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const nextGraph = await getKnowledgeGraphForDraft(taskId, graph.draft_id);
      setGraph(nextGraph);
      setSelectedTripleId((current) => keepOrFirstTripleId(nextGraph, current));
      setMessage("知识图谱三元组已刷新。");
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "知识图谱刷新失败，请稍后重试。");
    } finally {
      setPending(false);
    }
  }

  async function rebuildGraph() {
    if (!graph) {
      setErrorMessage("暂无知识图谱可重建，请先生成报告初稿。");
      return;
    }
    setPending(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const result = await rebuildKnowledgeGraphForDraft(taskId, graph.draft_id, { force, created_by: "local-user" });
      setGraph(result.graph);
      setSelectedTripleId((current) => keepOrFirstTripleId(result.graph, current));
      setMessage(result.created ? "知识图谱三元组已重建并保存快照。" : "知识图谱未发生变化，已复用现有快照。");
      window.dispatchEvent(new CustomEvent(EVIDENCE_MAP_REFRESH_EVENT, { detail: { taskId, draftId: graph.draft_id } }));
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "知识图谱重建失败，请稍后重试。");
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
        <MetricCard label="三元组" value={triples.length} icon={<Table2 className="size-4" />} />
        <MetricCard label="关系" value={graph?.summary.relation_count ?? 0} icon={<GitBranch className="size-4" />} tone="blue" />
        <MetricCard label="实体" value={graph?.summary.entity_count ?? 0} icon={<Sparkles className="size-4" />} tone="emerald" />
        <MetricCard label="证据" value={graph?.summary.evidence_count ?? 0} icon={<Search className="size-4" />} tone="amber" />
        <MetricCard label="覆盖" value={`${graph?.summary.citation_coverage_percent ?? 0}%`} icon={<Search className="size-4" />} tone="slate" />
        <MetricCard label="风险" value={riskCount} icon={<AlertTriangle className="size-4" />} tone="red" />
      </section>

      <section className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 px-5 py-4">
          <div className="min-w-0 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-slate-900">知识图谱三元组</h2>
              {graph ? (
                <>
                  <Badge className="bg-slate-100 text-slate-600">v{graph.draft_version}</Badge>
                  <Badge className="bg-indigo-50 text-indigo-700">{graph.template_name ?? graph.report_template ?? "未命名模板"}</Badge>
                  <Badge className="bg-blue-50 text-blue-700">{graph.graph_version}</Badge>
                  <Badge className="bg-slate-100 text-slate-600">{graph.enrichment_mode}</Badge>
                </>
              ) : (
                <Badge className="bg-slate-100 text-slate-500">暂无图谱</Badge>
              )}
            </div>
            {graph ? (
              <p className="text-xs text-slate-500">
                {formatDateTime(graph.generated_at)} · {shortChecksum(graph.graph_fingerprint)} · {triples.length} 组三元组 / {graph.summary.node_count} 个节点
              </p>
            ) : (
              <p className="text-xs text-slate-500">尚未生成知识图谱，请先完成报告初稿。</p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label className="flex h-10 items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 text-sm text-slate-700">
              <input
                type="checkbox"
                className="size-4 rounded border-slate-300 text-indigo-600"
                checked={force}
                disabled={pending || !graph}
                onChange={(event) => setForce(event.target.checked)}
              />
              强制重建
            </label>
            <Button type="button" variant="outline" className="gap-2" disabled={pending || !graph} onClick={refreshGraph}>
              <RefreshCw className={`size-4 ${pending ? "animate-spin" : ""}`} />
              刷新
            </Button>
            <Button type="button" className="gap-2 bg-indigo-600 hover:bg-indigo-700" disabled={pending || !graph} onClick={rebuildGraph}>
              {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <Sparkles className="size-4" />}
              重建三元组
            </Button>
          </div>
        </div>

        <div className="border-b border-slate-100 px-5 py-4">
          <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center">
            <Input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="搜索主体、谓词、客体、证据或来源"
              aria-label="搜索知识图谱三元组"
            />
            <div className="flex flex-wrap gap-2">
              {focusOptions.map((option) => {
                const active = focus === option.key;
                return (
                  <button
                    key={option.key}
                    type="button"
                    className={`inline-flex h-9 items-center gap-2 rounded-md border px-3 text-sm font-medium transition-colors ${
                      active ? "border-indigo-200 bg-indigo-50 text-indigo-700" : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                    }`}
                    aria-pressed={active}
                    onClick={() => setFocus(option.key)}
                  >
                    {option.icon}
                    {option.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {(message || errorMessage) && (
          <div
            className={`mx-5 mt-5 rounded-lg border px-4 py-3 text-sm ${
              errorMessage ? "border-red-200 bg-red-50 text-red-700" : "border-emerald-200 bg-emerald-50 text-emerald-700"
            }`}
            role="status"
          >
            {errorMessage ?? message}
          </div>
        )}

        {graph?.warnings?.length ? (
          <div className="mx-5 mt-5 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            <p className="font-semibold">图谱警告</p>
            <ul className="mt-2 space-y-1">
              {graph.warnings.map((warning) => (
                <li key={warning}>- {warning}</li>
              ))}
            </ul>
          </div>
        ) : null}

        {graph ? (
          visibleTriples.length > 0 ? (
            <div className={layout === "full" ? "grid gap-0 xl:grid-cols-[minmax(0,1fr)_420px]" : "grid gap-0"}>
              <TripleTable triples={visibleTriples} selectedTripleId={selectedTriple?.triple_id ?? null} onSelect={setSelectedTripleId} />
              <TripleDetail graph={graph} triple={selectedTriple} />
            </div>
          ) : (
            <div className="px-5 py-14 text-center text-sm text-slate-400">当前筛选条件下没有可显示的三元组。</div>
          )
        ) : (
          <div className="px-5 py-14 text-center text-sm text-slate-400">暂无知识图谱三元组。</div>
        )}
      </section>
    </section>
  );
}

function TripleTable({
  triples,
  selectedTripleId,
  onSelect
}: {
  triples: KnowledgeGraphTriple[];
  selectedTripleId: string | null;
  onSelect: (tripleId: string) => void;
}) {
  return (
    <div className="overflow-x-auto border-b border-slate-100 xl:border-b-0 xl:border-r xl:border-slate-100">
      <div className="max-h-[680px] overflow-y-auto">
        <table className="w-full min-w-[920px] table-fixed border-collapse text-left text-sm">
          <colgroup>
            <col className="w-[26%]" />
            <col className="w-[20%]" />
            <col className="w-[26%]" />
            <col className="w-[14%]" />
            <col className="w-[14%]" />
          </colgroup>
          <thead className="sticky top-0 z-10 bg-slate-50 text-xs font-semibold text-slate-500">
            <tr>
              <th className="border-b border-slate-100 px-5 py-3">主体</th>
              <th className="border-b border-slate-100 px-5 py-3">谓词</th>
              <th className="border-b border-slate-100 px-5 py-3">客体</th>
              <th className="border-b border-slate-100 px-5 py-3">状态</th>
              <th className="border-b border-slate-100 px-5 py-3">证据 / 来源</th>
            </tr>
          </thead>
          <tbody>
            {triples.map((triple) => {
              const selected = triple.triple_id === selectedTripleId;
              return (
                <tr
                  key={triple.triple_id}
                  tabIndex={0}
                  className={`cursor-pointer border-b border-slate-100 transition-colors last:border-b-0 ${
                    selected ? "bg-indigo-50/70" : "bg-white hover:bg-slate-50"
                  }`}
                  aria-pressed={selected}
                  onClick={() => onSelect(triple.triple_id)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onSelect(triple.triple_id);
                    }
                  }}
                >
                  <td className="px-5 py-4 align-top">
                    <EntityCell label={triple.subject_label} type={triple.subject_type} nodeId={triple.subject_node_id} />
                  </td>
                  <td className="px-5 py-4 align-top">
                    <p className="break-words text-sm font-semibold text-slate-800">{predicateLabel(triple)}</p>
                    <p className="mt-1 break-all font-mono text-[11px] text-slate-400">{triple.predicate}</p>
                  </td>
                  <td className="px-5 py-4 align-top">
                    <EntityCell label={triple.object_label} type={triple.object_type} nodeId={triple.object_node_id} />
                  </td>
                  <td className="px-5 py-4 align-top">
                    <Badge className={statusBadgeClass(triple.status)}>{statusLabel(triple.status)}</Badge>
                    {typeof triple.score === "number" && <p className="mt-2 text-xs text-slate-400">评分 {triple.score}</p>}
                  </td>
                  <td className="px-5 py-4 align-top">
                    <div className="flex flex-wrap gap-2">
                      <Badge className="bg-amber-50 text-amber-700">证据 {triple.evidence_ids.length}</Badge>
                      <Badge className="bg-emerald-50 text-emerald-700">来源 {triple.source_ids.length}</Badge>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function EntityCell({ label, type, nodeId }: { label: string; type: string; nodeId: string }) {
  return (
    <div className="min-w-0 space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <Badge className="bg-slate-100 text-slate-600">{nodeTypeLabel(type)}</Badge>
      </div>
      <p className="break-words text-sm font-semibold leading-5 text-slate-900">{label}</p>
      <p className="break-all font-mono text-[11px] text-slate-400">{nodeId}</p>
    </div>
  );
}

function TripleDetail({ graph, triple }: { graph: KnowledgeGraphRead; triple: KnowledgeGraphTriple | null }) {
  const metadataRows = triple ? readableMetadata(triple.metadata).slice(0, 10) : [];
  const provenanceRows = triple ? triple.provenance.slice(0, 8) : [];
  const predicateEntries = sortCountEntries(graph.summary.relation_type_counts).slice(0, 8);

  if (!triple) {
    return (
      <aside className="px-5 py-5 text-sm text-slate-400">
        <p>暂无三元组详情。</p>
      </aside>
    );
  }

  return (
    <aside className="space-y-5 px-5 py-5">
      <section>
        <div className="flex flex-wrap items-center gap-2">
          <Badge className="bg-slate-100 text-slate-600">{nodeTypeLabel(triple.subject_type)}</Badge>
          <Badge className="bg-indigo-50 text-indigo-700">{predicateLabel(triple)}</Badge>
          <Badge className="bg-slate-100 text-slate-600">{nodeTypeLabel(triple.object_type)}</Badge>
          <Badge className={statusBadgeClass(triple.status)}>{statusLabel(triple.status)}</Badge>
        </div>
        <div className="mt-4 space-y-3">
          <DetailBlock label="主体" value={triple.subject_label} meta={triple.subject_node_id} />
          <DetailBlock label="谓词" value={predicateLabel(triple)} meta={triple.predicate} />
          <DetailBlock label="客体" value={triple.object_label} meta={triple.object_node_id} />
        </div>
      </section>

      <section className="grid gap-2 sm:grid-cols-2 xl:grid-cols-1">
        <DetailChip label="三元组 ID" value={triple.triple_id} mono />
        <DetailChip label="评分" value={typeof triple.score === "number" ? String(triple.score) : "-"} />
        <DetailChip label="证据 ID" value={formatIdList(triple.evidence_ids)} mono />
        <DetailChip label="来源 ID" value={formatIdList(triple.source_ids)} mono />
      </section>

      {metadataRows.length > 0 && (
        <section className="border-t border-slate-100 pt-4">
          <p className="text-xs font-semibold text-slate-400">元数据</p>
          <div className="mt-3 space-y-3">
            {metadataRows.map(([key, value]) => (
              <div key={key}>
                <p className="text-xs text-slate-400">{metadataLabel(key)}</p>
                <p className="mt-1 break-words text-xs leading-5 text-slate-700">{value}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {provenanceRows.length > 0 && (
        <section className="border-t border-slate-100 pt-4">
          <p className="text-xs font-semibold text-slate-400">溯源</p>
          <div className="mt-3 space-y-2">
            {provenanceRows.map((item, index) => (
              <div key={`${String(item.unit_type ?? "unit")}-${String(item.unit_id ?? index)}-${index}`} className="rounded-md border border-slate-100 bg-slate-50 px-3 py-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className="bg-white text-slate-600">{provenanceUnitLabel(String(item.unit_type ?? "unknown"))}</Badge>
                  <span className="text-xs text-slate-500">{String(item.relation_type ?? "relation")}</span>
                  {item.node_role ? <span className="text-xs text-slate-400">{nodeRoleLabel(String(item.node_role))}</span> : null}
                </div>
                <p className="mt-2 break-words text-xs leading-5 text-slate-500">{provenanceSummary(item)}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="border-t border-slate-100 pt-4">
        <p className="text-xs font-semibold text-slate-400">谓词分布</p>
        <div className="mt-3 space-y-2">
          {predicateEntries.map(([type, count]) => (
            <CountRow key={type} label={edgeTypeLabel(type)} value={count} />
          ))}
        </div>
      </section>

      <section className="border-t border-slate-100 pt-4">
        <p className="text-xs font-semibold text-slate-400">快照</p>
        <div className="mt-3 space-y-3 text-xs text-slate-500">
          <DetailChip label="快照 ID" value={graph.snapshot_artifact_id ?? "-"} mono />
          <DetailChip label="JSON 路径" value={graph.snapshot_path ?? "-"} mono />
        </div>
      </section>
    </aside>
  );
}

function MetricCard({
  label,
  value,
  icon,
  tone = "slate"
}: {
  label: string;
  value: number | string;
  icon: ReactNode;
  tone?: "slate" | "blue" | "emerald" | "amber" | "red";
}) {
  const colorClass = {
    slate: "text-slate-900",
    blue: "text-blue-700",
    emerald: "text-emerald-700",
    amber: "text-amber-700",
    red: "text-red-700"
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

function DetailBlock({ label, value, meta }: { label: string; value: string; meta: string }) {
  return (
    <div className="rounded-md border border-slate-100 bg-slate-50 px-3 py-2">
      <p className="text-[11px] font-semibold text-slate-400">{label}</p>
      <p className="mt-1 break-words text-sm font-semibold leading-5 text-slate-900">{value}</p>
      <p className="mt-1 break-all font-mono text-[11px] text-slate-400">{meta}</p>
    </div>
  );
}

function DetailChip({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="rounded-md border border-slate-100 bg-slate-50 px-3 py-2">
      <p className="text-[11px] text-slate-400">{label}</p>
      <p className={`mt-1 break-words text-xs leading-5 text-slate-700 ${mono ? "font-mono" : ""}`}>{value}</p>
    </div>
  );
}

function CountRow({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex items-center justify-between rounded-md border border-slate-100 bg-slate-50 px-3 py-2">
      <span className="text-xs text-slate-600">{label}</span>
      <Badge className="bg-white text-slate-600">{value}</Badge>
    </div>
  );
}

function graphTriples(graph: KnowledgeGraphRead | null): KnowledgeGraphTriple[] {
  if (!graph) {
    return [];
  }
  const maybeGraph = graph as KnowledgeGraphRead & { triples?: KnowledgeGraphTriple[] };
  return Array.isArray(maybeGraph.triples) ? maybeGraph.triples : [];
}

function firstTripleId(graph: KnowledgeGraphRead | null): string | null {
  return graphTriples(graph)[0]?.triple_id ?? null;
}

function keepOrFirstTripleId(graph: KnowledgeGraphRead, current: string | null): string | null {
  const triples = graphTriples(graph);
  return current && triples.some((triple) => triple.triple_id === current) ? current : triples[0]?.triple_id ?? null;
}

function buildVisibleTriples(triples: KnowledgeGraphTriple[], focus: TripleFocus, query: string): KnowledgeGraphTriple[] {
  const normalizedQuery = query.trim().toLocaleLowerCase();
  return triples.filter((triple) => matchesFocus(triple, focus) && (!normalizedQuery || buildSearchBlob(triple).includes(normalizedQuery)));
}

function matchesFocus(triple: KnowledgeGraphTriple, focus: TripleFocus): boolean {
  if (focus === "all") {
    return true;
  }
  if (focus === "risk") {
    return riskStatuses.has(triple.status) || triple.subject_type === "gap" || triple.object_type === "gap";
  }
  if (focus === "entity") {
    return entityNodeTypes.has(triple.subject_type) || entityNodeTypes.has(triple.object_type) || triple.predicate.endsWith("_entity");
  }
  if (focus === "chart") {
    return triple.subject_type === "chart" || triple.object_type === "chart" || triple.predicate.includes("chart");
  }
  if (focus === "context") {
    return contextNodeTypes.has(triple.subject_type) || contextNodeTypes.has(triple.object_type) || triple.predicate === "task_context";
  }
  if (focus === "support") {
    return supportPredicates.has(triple.predicate);
  }
  return true;
}

function buildSearchBlob(triple: KnowledgeGraphTriple): string {
  const parts = [
    triple.triple_id,
    triple.subject_node_id,
    triple.subject_label,
    triple.subject_type,
    triple.predicate,
    predicateLabel(triple),
    triple.object_node_id,
    triple.object_label,
    triple.object_type,
    triple.status,
    ...triple.evidence_ids,
    ...triple.source_ids
  ];
  for (const [key, value] of Object.entries(triple.metadata)) {
    parts.push(key, stringifyValue(value));
  }
  for (const item of triple.provenance) {
    for (const [key, value] of Object.entries(item)) {
      parts.push(key, stringifyValue(value));
    }
  }
  return parts.join(" ").toLocaleLowerCase();
}

function isRefreshDetail(value: unknown): value is { taskId: string; draftId: string } {
  if (!value || typeof value !== "object") {
    return false;
  }
  const detail = value as { taskId?: unknown; draftId?: unknown };
  return typeof detail.taskId === "string" && typeof detail.draftId === "string";
}

function predicateLabel(triple: KnowledgeGraphTriple): string {
  return edgeTypeLabel(triple.predicate) || triple.predicate_label || triple.predicate;
}

function edgeTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    task_context: "任务上下文",
    task_draft: "任务生成初稿",
    draft_base_map: "初稿投影",
    section_claim: "章节包含结论",
    claim_evidence: "结论由证据支持",
    claim_gap: "结论存在证据缺口",
    evidence_source: "证据来自资料",
    draft_chart: "初稿包含图表",
    chart_evidence: "图表引用证据",
    chart_indicator: "图表指标",
    section_concept: "章节主题",
    task_entity: "任务关联实体",
    draft_entity: "初稿关联实体",
    section_entity: "章节关联实体",
    claim_entity: "结论提及实体",
    evidence_entity: "证据提及实体",
    source_entity: "来源提及实体",
    chart_entity: "图表提及实体",
    entity_related: "实体共现"
  };
  return labels[type] ?? type;
}

function nodeTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    task: "任务",
    draft: "初稿",
    section: "章节",
    claim: "结论",
    chart: "图表",
    evidence: "证据",
    source: "来源",
    gap: "缺口",
    industry: "行业",
    region: "地区",
    time_range: "时间",
    goal: "目标",
    audience: "受众",
    scope: "范围",
    template: "模板",
    entity: "实体",
    company: "公司",
    organization: "组织",
    policy: "政策",
    product: "产品",
    indicator: "指标",
    event: "事件",
    concept: "概念"
  };
  return labels[type] ?? type;
}

function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    active: "有效",
    derived: "推导",
    draft: "草稿",
    ready: "就绪",
    direct_support: "直接支持",
    weak_support: "弱支持",
    missing_evidence: "缺少证据",
    source_unavailable: "来源不可用",
    untraced: "未追踪",
    needs_evidence: "待补证据",
    failed: "失败"
  };
  return labels[status] ?? status;
}

function statusBadgeClass(status: string): string {
  if (status === "direct_support" || status === "ready" || status === "active") {
    return "bg-emerald-50 text-emerald-700";
  }
  if (status === "weak_support" || status === "needs_evidence") {
    return "bg-amber-50 text-amber-700";
  }
  if (status === "missing_evidence" || status === "source_unavailable" || status === "failed") {
    return "bg-red-50 text-red-700";
  }
  if (status === "untraced") {
    return "bg-slate-100 text-slate-600";
  }
  return "bg-blue-50 text-blue-700";
}

function readableMetadata(metadata: Record<string, unknown>): Array<[string, string]> {
  return Object.entries(metadata)
    .map(([key, value]) => [key, stringifyValue(value)] as [string, string])
    .filter(([, value]) => value.length > 0 && value !== "{}" && value !== "[]");
}

function stringifyValue(value: unknown): string {
  if (value === null || value === undefined) {
    return "";
  }
  if (typeof value === "string") {
    return value;
  }
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  if (Array.isArray(value)) {
    return value.map((item) => stringifyValue(item)).filter(Boolean).join("、");
  }
  const serialized = JSON.stringify(value);
  return serialized ?? "";
}

function metadataLabel(key: string): string {
  const labels: Record<string, string> = {
    edge_id: "关系 ID",
    edge_type: "关系类型",
    source_node_id: "源节点",
    target_node_id: "目标节点",
    subject_entity_id: "主体实体",
    object_entity_id: "客体实体",
    relation_type: "关系类型",
    evidence_id: "证据 ID",
    evidence_ids: "证据 ID",
    source_id: "来源 ID",
    source_ids: "来源 ID",
    unit_id: "单元 ID",
    unit_type: "单元类型",
    matched_text: "匹配文本",
    entity_type: "实体类型",
    chart_id: "图表 ID",
    point_index: "数据点序号"
  };
  return labels[key] ?? key;
}

function provenanceUnitLabel(unitType: string): string {
  const labels: Record<string, string> = {
    relation: "关系",
    task: "任务",
    draft: "初稿",
    section: "章节",
    claim: "结论",
    evidence: "证据",
    source: "来源",
    chart: "图表",
    subject: "主题"
  };
  return labels[unitType] ?? unitType;
}

function nodeRoleLabel(role: string): string {
  if (role === "subject") {
    return "主体";
  }
  if (role === "object") {
    return "客体";
  }
  return role;
}

function provenanceSummary(item: Record<string, unknown>): string {
  const pairs = Object.entries(item)
    .filter(([key]) => !["unit_type", "relation_type", "node_role"].includes(key))
    .map(([key, value]) => `${metadataLabel(key)}: ${stringifyValue(value)}`)
    .filter((value) => !value.endsWith(": "));
  return pairs.length > 0 ? pairs.join("；") : "无额外溯源信息";
}

function sortCountEntries(counts: Record<string, number>): Array<[string, number]> {
  return Object.entries(counts).sort((left, right) => right[1] - left[1] || left[0].localeCompare(right[0]));
}

function formatIdList(ids: string[]): string {
  if (ids.length === 0) {
    return "-";
  }
  if (ids.length <= 3) {
    return ids.join("、");
  }
  return `${ids.slice(0, 3).join("、")} 等 ${ids.length} 项`;
}

function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  }).format(date);
}

function shortChecksum(value: string): string {
  return value.length > 12 ? value.slice(0, 12) : value;
}
