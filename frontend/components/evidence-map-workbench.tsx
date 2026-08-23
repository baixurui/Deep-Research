"use client";

import { AlertTriangle, FileSearch, Network, RefreshCw, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { getEvidenceMapForDraft, translateApiErrorMessage } from "../lib/api-client";
import { EVIDENCE_MAP_REFRESH_EVENT } from "../lib/client-events";
import type { EvidenceMap, EvidenceMapEdge, EvidenceMapNode, ResearchReportDraft } from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";

type EvidenceMapWorkbenchProps = {
  taskId: string;
  draft: ResearchReportDraft | null;
  initialMap: EvidenceMap | null;
};

type FilterKey = "all" | "risk" | "direct_support" | "weak_support" | "missing_evidence" | "source_unavailable" | "untraced";

type PositionedNode = EvidenceMapNode & {
  x: number;
  y: number;
};

const filters: Array<{ key: FilterKey; label: string }> = [
  { key: "all", label: "全部" },
  { key: "risk", label: "风险" },
  { key: "direct_support", label: "直接支撑" },
  { key: "weak_support", label: "弱证据" },
  { key: "missing_evidence", label: "缺证" },
  { key: "source_unavailable", label: "不可复查" },
  { key: "untraced", label: "未溯源" }
];

const graphLanes = [
  { key: "section", label: "章节", x: 72 },
  { key: "claim", label: "Claim", x: 292 },
  { key: "evidence", label: "Evidence", x: 522 },
  { key: "source_gap", label: "Source / Gap", x: 752 }
] as const;

const laneX: Record<string, number> = Object.fromEntries(graphLanes.map((lane) => [lane.key, lane.x]));

const nodeTypeLabels: Record<string, string> = {
  section: "章节",
  claim: "Claim",
  evidence: "Evidence",
  source: "Source",
  gap: "Gap"
};

const nodeWidth = 168;
const nodeHeight = 58;
const rowGap = 88;

export function EvidenceMapWorkbench({ taskId, draft, initialMap }: EvidenceMapWorkbenchProps) {
  const [map, setMap] = useState<EvidenceMap | null>(initialMap);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(initialMap?.nodes[0]?.node_id ?? null);
  const [filter, setFilter] = useState<FilterKey>("all");
  const [pending, setPending] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const graph = useMemo(() => buildVisibleGraph(map, filter), [map, filter]);
  const selectedNode = graph.nodes.find((node) => node.node_id === selectedNodeId) ?? graph.nodes[0] ?? null;
  const connectedEdges = selectedNode ? graph.edges.filter((edge) => edge.source_node_id === selectedNode.node_id || edge.target_node_id === selectedNode.node_id) : [];

  useEffect(() => {
    setMap(initialMap);
    setSelectedNodeId(initialMap?.nodes[0]?.node_id ?? null);
  }, [draft?.draft_id, initialMap]);

  const refreshMap = useCallback(async () => {
    if (!draft) {
      return;
    }
    setPending(true);
    setErrorMessage(null);
    try {
      const nextMap = await getEvidenceMapForDraft(taskId, draft.draft_id);
      setMap(nextMap);
      setSelectedNodeId((current) => (current && nextMap.nodes.some((node) => node.node_id === current) ? current : (nextMap.nodes[0]?.node_id ?? null)));
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "证据图谱加载失败，请稍后重试。");
    } finally {
      setPending(false);
    }
  }, [draft, taskId]);

  useEffect(() => {
    if (!draft) {
      return;
    }
    const draftId = draft.draft_id;

    function handleRefresh(event: Event) {
      const detail = event instanceof CustomEvent ? event.detail : null;
      if (isRefreshDetail(detail)) {
        if (detail.taskId !== taskId || detail.draftId !== draftId) {
          return;
        }
      }
      void refreshMap();
    }

    window.addEventListener(EVIDENCE_MAP_REFRESH_EVENT, handleRefresh);
    return () => window.removeEventListener(EVIDENCE_MAP_REFRESH_EVENT, handleRefresh);
  }, [draft, refreshMap, taskId]);

  if (!draft) {
    return <section className="rounded-xl border border-dashed border-slate-200 bg-white px-5 py-10 text-center text-sm text-slate-400">暂无证据图谱</section>;
  }

  return (
    <section className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-4">
        <Stat label="图谱节点" value={map?.summary.node_count ?? 0} icon={<Network className="size-4" />} />
        <Stat label="引用覆盖率" value={`${map?.summary.citation_coverage_percent ?? 0}%`} tone="blue" icon={<ShieldCheck className="size-4" />} />
        <Stat label="风险链路" value={riskCount(map)} tone="amber" icon={<AlertTriangle className="size-4" />} />
        <Stat label="未溯源" value={map?.summary.untraced_edge_count ?? 0} tone="slate" icon={<FileSearch className="size-4" />} />
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">交互式证据图谱</h2>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <Badge className="bg-slate-100 text-slate-600">v{map?.draft_version ?? draft.version}</Badge>
              {map?.template_name && <Badge className="bg-cyan-50 text-cyan-700">{map.template_name}</Badge>}
              <Badge className="bg-indigo-50 text-indigo-700">{map?.summary.edge_count ?? 0} 条链路</Badge>
            </div>
          </div>
          <Button type="button" variant="outline" className="gap-2" disabled={pending} onClick={refreshMap}>
            <RefreshCw className={`size-4 ${pending ? "animate-spin" : ""}`} />
            刷新图谱
          </Button>
        </div>

        <div className="flex flex-wrap gap-2 border-b border-slate-100 px-5 py-4">
          {filters.map((item) => (
            <button
              key={item.key}
              type="button"
              className={`h-9 rounded-md border px-3 text-sm font-medium transition-colors ${
                filter === item.key ? "border-indigo-200 bg-indigo-50 text-indigo-700" : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
              onClick={() => setFilter(item.key)}
            >
              {item.label}
            </button>
          ))}
        </div>

        {errorMessage && <div className="mx-5 mt-5 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{errorMessage}</div>}

        {map && graph.nodes.length > 0 ? (
          <div className="grid gap-0 xl:grid-cols-[minmax(0,1fr)_320px]">
            <div className="overflow-auto border-b border-slate-100 xl:border-b-0 xl:border-r">
              <EvidenceGraph nodes={graph.nodes} edges={graph.edges} selectedNodeId={selectedNode?.node_id ?? null} onSelectNode={setSelectedNodeId} />
            </div>
            <NodeDetail node={selectedNode} edges={connectedEdges} />
          </div>
        ) : (
          <div className="px-5 py-12 text-center text-sm text-slate-400">暂无可展示链路</div>
        )}
      </section>
    </section>
  );
}

function EvidenceGraph({
  nodes,
  edges,
  selectedNodeId,
  onSelectNode
}: {
  nodes: EvidenceMapNode[];
  edges: EvidenceMapEdge[];
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
}) {
  const positioned = positionNodes(nodes);
  const nodeById = new Map(positioned.map((node) => [node.node_id, node]));
  const height = Math.max(360, Math.max(...positioned.map((node) => node.y + nodeHeight + 56), 360));

  return (
    <svg className="min-w-[960px]" viewBox={`0 0 960 ${height}`} role="img" aria-label="证据图谱">
      {graphLanes.map((lane) => (
        <g key={lane.key}>
          <text x={lane.x} y={28} className="fill-slate-400 text-[12px] font-semibold">
            {lane.label}
          </text>
          <line x1={lane.x - 16} y1={40} x2={lane.x - 16} y2={height - 28} className="stroke-slate-100" strokeWidth="1" />
        </g>
      ))}

      {edges.map((edge) => {
        const source = nodeById.get(edge.source_node_id);
        const target = nodeById.get(edge.target_node_id);
        if (!source || !target) {
          return null;
        }
        const selected = selectedNodeId === source.node_id || selectedNodeId === target.node_id;
        return <GraphEdge key={edge.edge_id} edge={edge} source={source} target={target} selected={selected} />;
      })}

      {positioned.map((node) => (
        <GraphNode key={node.node_id} node={node} selected={selectedNodeId === node.node_id} onSelect={() => onSelectNode(node.node_id)} />
      ))}
    </svg>
  );
}

function GraphEdge({ edge, source, target, selected }: { edge: EvidenceMapEdge; source: PositionedNode; target: PositionedNode; selected: boolean }) {
  const x1 = source.x + nodeWidth;
  const y1 = source.y + nodeHeight / 2;
  const x2 = target.x;
  const y2 = target.y + nodeHeight / 2;
  const mid = Math.max(32, (x2 - x1) / 2);
  const path = `M ${x1} ${y1} C ${x1 + mid} ${y1}, ${x2 - mid} ${y2}, ${x2} ${y2}`;
  return <path d={path} className={edgeStrokeClass(edge.status, selected)} fill="none" strokeWidth={selected ? 3 : 2} />;
}

function GraphNode({ node, selected, onSelect }: { node: PositionedNode; selected: boolean; onSelect: () => void }) {
  return (
    <g className="cursor-pointer" onClick={onSelect} role="button" tabIndex={0} onKeyDown={(event) => event.key === "Enter" && onSelect()}>
      <rect
        x={node.x}
        y={node.y}
        width={nodeWidth}
        height={nodeHeight}
        rx={8}
        className={`${nodeFillClass(node)} ${selected ? "stroke-indigo-500" : "stroke-slate-200"}`}
        strokeWidth={selected ? 2 : 1}
      />
      <text x={node.x + 12} y={node.y + 22} className="fill-slate-900 text-[12px] font-semibold">
        {truncate(node.title, 18)}
      </text>
      <text x={node.x + 12} y={node.y + 42} className="fill-slate-500 text-[11px]">
        {truncate(node.subtitle || statusLabel(node.status), 20)}
      </text>
      {typeof node.score === "number" && (
        <text x={node.x + nodeWidth - 34} y={node.y + 42} className="fill-slate-400 text-[11px]">
          {node.score}
        </text>
      )}
    </g>
  );
}

function NodeDetail({ node, edges }: { node: EvidenceMapNode | null; edges: EvidenceMapEdge[] }) {
  if (!node) {
    return <aside className="px-5 py-5 text-sm text-slate-400">暂无节点</aside>;
  }
  const metadataRows = readableMetadata(node.metadata).slice(0, 8);
  return (
    <aside className="px-5 py-5">
      <div className="flex flex-wrap items-center gap-2">
        <Badge className="bg-slate-100 text-slate-600">{nodeTypeLabels[node.node_type] ?? node.node_type}</Badge>
        <Badge className={statusBadgeClass(node.status)}>{statusLabel(node.status)}</Badge>
        {typeof node.score === "number" && <span className="text-xs text-slate-400">评分 {node.score}</span>}
      </div>
      <h3 className="mt-3 text-sm font-semibold leading-6 text-slate-900">{node.title}</h3>
      {node.subtitle && <p className="mt-1 text-xs leading-5 text-slate-500">{node.subtitle}</p>}

      {metadataRows.length > 0 && (
        <div className="mt-4 space-y-3">
          {metadataRows.map(([key, value]) => (
            <div key={key}>
              <p className="text-xs text-slate-400">{metadataLabel(key)}</p>
              <p className="mt-1 break-words text-xs leading-5 text-slate-700">{value}</p>
            </div>
          ))}
        </div>
      )}

      {edges.length > 0 && (
        <div className="mt-5 border-t border-slate-100 pt-4">
          <p className="text-xs font-semibold text-slate-400">关联链路</p>
          <div className="mt-3 space-y-2">
            {edges.slice(0, 6).map((edge) => (
              <div key={edge.edge_id} className="rounded-md border border-slate-100 bg-slate-50 px-3 py-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className={statusBadgeClass(edge.status)}>{statusLabel(edge.status)}</Badge>
                  <span className="text-xs text-slate-500">{edge.label}</span>
                </div>
                {readString(edge.metadata.support_reason) && <p className="mt-2 text-xs leading-5 text-slate-500">{readString(edge.metadata.support_reason)}</p>}
              </div>
            ))}
          </div>
        </div>
      )}
    </aside>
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
  tone?: "slate" | "blue" | "amber";
  icon: ReactNode;
}) {
  const colorClass = {
    slate: "text-slate-900",
    blue: "text-blue-700",
    amber: "text-amber-700"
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

function buildVisibleGraph(map: EvidenceMap | null, filter: FilterKey): { nodes: EvidenceMapNode[]; edges: EvidenceMapEdge[] } {
  if (!map) {
    return { nodes: [], edges: [] };
  }
  if (filter === "all") {
    return { nodes: map.nodes, edges: map.edges };
  }

  const primaryEdges = map.edges.filter((edge) => edge.edge_type === "claim_evidence" || edge.edge_type === "claim_gap").filter((edge) => edgeMatchesFilter(edge, filter));
  const visibleNodeIds = new Set<string>();
  for (const edge of primaryEdges) {
    visibleNodeIds.add(edge.source_node_id);
    visibleNodeIds.add(edge.target_node_id);
  }

  const contextEdges = map.edges.filter((edge) => {
    if (primaryEdges.some((primary) => primary.edge_id === edge.edge_id)) {
      return true;
    }
    if (edge.edge_type === "section_claim" && visibleNodeIds.has(edge.target_node_id)) {
      visibleNodeIds.add(edge.source_node_id);
      return true;
    }
    if (edge.edge_type === "evidence_source" && visibleNodeIds.has(edge.source_node_id)) {
      visibleNodeIds.add(edge.target_node_id);
      return true;
    }
    return false;
  });

  return {
    nodes: map.nodes.filter((node) => visibleNodeIds.has(node.node_id)),
    edges: contextEdges
  };
}

function edgeMatchesFilter(edge: EvidenceMapEdge, filter: FilterKey): boolean {
  if (filter === "risk") {
    return ["weak_support", "missing_evidence", "source_unavailable", "untraced"].includes(edge.status);
  }
  return edge.status === filter;
}

function positionNodes(nodes: EvidenceMapNode[]): PositionedNode[] {
  const laneCounts = new Map<string, number>();
  return nodes.map((node) => {
    const lane = graphLaneKey(node.node_type);
    const index = laneCounts.get(lane) ?? 0;
    laneCounts.set(lane, index + 1);
    return {
      ...node,
      x: laneX[lane] ?? 72,
      y: 56 + index * rowGap
    };
  });
}

function graphLaneKey(nodeType: string): string {
  return nodeType === "source" || nodeType === "gap" ? "source_gap" : nodeType;
}

function riskCount(map: EvidenceMap | null): number {
  if (!map) {
    return 0;
  }
  return map.summary.weak_support_count + map.summary.missing_evidence_count + map.summary.source_unavailable_count + map.summary.untraced_edge_count;
}

function nodeFillClass(node: EvidenceMapNode): string {
  const fill = {
    section: "fill-slate-50",
    claim: "fill-white",
    evidence: "fill-blue-50",
    source: "fill-emerald-50",
    gap: "fill-amber-50"
  }[node.node_type];
  return fill ?? "fill-white";
}

function edgeStrokeClass(status: string, selected: boolean): string {
  const color = {
    direct_support: "stroke-emerald-500",
    weak_support: "stroke-amber-500",
    missing_evidence: "stroke-red-500",
    source_unavailable: "stroke-rose-500",
    untraced: "stroke-slate-300"
  }[status];
  return `${color ?? "stroke-slate-300"} ${selected ? "opacity-100" : "opacity-70"}`;
}

function statusBadgeClass(status: string): string {
  const classes: Record<string, string> = {
    direct_support: "bg-emerald-50 text-emerald-700",
    weak_support: "bg-amber-50 text-amber-700",
    missing_evidence: "bg-red-50 text-red-700",
    source_unavailable: "bg-rose-50 text-rose-700",
    untraced: "bg-slate-100 text-slate-600",
    ready: "bg-emerald-50 text-emerald-700",
    needs_evidence: "bg-amber-50 text-amber-700",
    supported: "bg-blue-50 text-blue-700",
    extracted: "bg-blue-50 text-blue-700",
    failed: "bg-red-50 text-red-700"
  };
  return classes[status] ?? "bg-slate-100 text-slate-600";
}

function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    direct_support: "直接支撑",
    weak_support: "弱证据",
    missing_evidence: "缺证",
    source_unavailable: "不可复查",
    untraced: "未溯源",
    ready: "可用",
    needs_evidence: "待补证",
    supported: "已绑定",
    extracted: "已抽取",
    failed: "失败"
  };
  return labels[status] ?? status;
}

function metadataLabel(key: string): string {
  const labels: Record<string, string> = {
    summary: "摘要",
    missing_evidence_note: "补证提示",
    claim_type: "Claim 类型",
    evidence_type: "证据类型",
    subject: "主题",
    quote: "原文片段",
    metric_name: "指标",
    value_text: "数值",
    source_location: "原文位置",
    confidence_score: "可信度",
    source_url: "来源 URL",
    publisher: "发布方",
    support_reason: "支撑说明"
  };
  return labels[key] ?? key;
}

function readableMetadata(metadata: Record<string, unknown>): Array<[string, string]> {
  return Object.entries(metadata)
    .map(([key, value]) => [key, stringifyValue(value)] as [string, string])
    .filter(([, value]) => value.length > 0);
}

function stringifyValue(value: unknown): string {
  if (value === null || value === undefined) {
    return "";
  }
  if (Array.isArray(value)) {
    return value.map((item) => String(item)).join("、");
  }
  if (typeof value === "object") {
    return "";
  }
  return String(value);
}

function readString(value: unknown): string | null {
  return typeof value === "string" && value.trim() ? value : null;
}

function isRefreshDetail(value: unknown): value is { taskId: string; draftId: string } {
  return (
    typeof value === "object" &&
    value !== null &&
    "taskId" in value &&
    "draftId" in value &&
    typeof value.taskId === "string" &&
    typeof value.draftId === "string"
  );
}

function truncate(value: string, length: number): string {
  return value.length <= length ? value : `${value.slice(0, length)}...`;
}
