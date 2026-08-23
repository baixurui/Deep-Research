import { agentRunStatusBadgeClass, agentRunStatusLabel } from "../lib/status";
import type { AgentRun } from "../lib/types";
import { Badge } from "./ui/badge";

type AgentRunTimelineProps = {
  runs: AgentRun[];
};

const agentLabels: Record<string, string> = {
  ChiefArchitect: "ChiefArchitect",
  DeepScout: "DeepScout",
  DataAnalyst: "DataAnalyst",
  LeadWriter: "LeadWriter",
  CodeWizard: "CodeWizard",
  CriticMaster: "CriticMaster"
};

const summaryLabels: Record<string, string> = {
  action: "动作",
  agent_split_count: "Agent 分工数",
  artifact_count: "产物数",
  candidate_count: "候选数",
  chart_count: "图表数",
  citation_count: "引用数",
  citation_coverage_percent: "引用覆盖率",
  created: "新建",
  created_count: "新增数",
  direct_support_percent: "直接支撑率",
  duplicate_count: "重复数",
  evidence_count: "证据数",
  failed_count: "失败数",
  generator_version: "生成器版本",
  handoff_to: "交接给",
  hypotheses_count: "假设数",
  imported_count: "导入数",
  model_name: "模型",
  outline_section_count: "大纲章节数",
  package_size_bytes: "包大小",
  plan_status: "计划状态",
  provider: "供应商",
  review_status: "门禁状态",
  score: "评分",
  section_count: "章节数",
  sections_needing_evidence_count: "待补证章节",
  sections_ready_count: "可审阅章节",
  source_count: "来源数",
  stage_count: "阶段数",
  status: "状态",
  warning_count: "警告数",
  blocker_count: "阻断数"
};

const actionLabels: Record<string, string> = {
  chart_draft_generation: "图表草稿生成",
  citation_trace_generation: "引用溯源",
  evidence_extraction: "证据抽取",
  file_ingestion: "文件接入",
  import_discovered_sources: "候选来源导入",
  quality_review: "质量门禁",
  report_draft_generation: "报告初稿",
  report_export: "版本导出",
  source_discovery: "资料发现",
  url_ingestion: "URL 接入"
};

export function AgentRunTimeline({ runs }: AgentRunTimelineProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white px-6 py-5">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-widest text-slate-400">Agent 运行轨迹</h2>
          <p className="mt-2 text-sm font-medium text-slate-700">共 {runs.length} 次运行</p>
        </div>
      </div>

      {runs.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-200 px-4 py-5 text-sm text-slate-500">暂无 Agent 运行记录</div>
      ) : (
        <ol className="space-y-4">
          {runs.map((run, index) => (
            <li key={run.run_id} className="relative border-l border-slate-200 pl-5">
              <span className="absolute -left-1.5 top-1.5 h-3 w-3 rounded-full border-2 border-white bg-slate-300 shadow-sm" />
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs text-slate-400">#{index + 1} · {formatDateTime(run.created_at)}</p>
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <p className="font-mono text-sm font-semibold text-slate-900">{agentLabels[run.agent_id] ?? run.agent_id}</p>
                    <Badge className={agentRunStatusBadgeClass(run.status)}>{agentRunStatusLabel(run.status)}</Badge>
                  </div>
                </div>
                {run.handoff_to && <span className="text-xs text-slate-500">交接给 {run.handoff_to}</span>}
              </div>

              {run.failure_reason && <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{run.failure_reason}</p>}

              <div className="mt-3 grid gap-3 lg:grid-cols-2">
                <SummaryBlock title="输入摘要" summary={run.input_summary} />
                <SummaryBlock title="输出摘要" summary={run.output_summary} />
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function SummaryBlock({ title, summary }: { title: string; summary: Record<string, unknown> }) {
  const entries = Object.entries(summary).filter(([, value]) => value !== null && value !== undefined && value !== "");
  if (entries.length === 0) {
    return (
      <div className="rounded-lg bg-slate-50 px-3 py-3">
        <p className="text-xs font-semibold text-slate-400">{title}</p>
        <p className="mt-2 text-xs text-slate-500">无</p>
      </div>
    );
  }

  return (
    <div className="rounded-lg bg-slate-50 px-3 py-3">
      <p className="text-xs font-semibold text-slate-400">{title}</p>
      <dl className="mt-2 grid gap-2">
        {entries.slice(0, 8).map(([key, value]) => (
          <div key={key} className="grid grid-cols-[96px_minmax(0,1fr)] gap-2 text-xs">
            <dt className="text-slate-400">{summaryLabel(key)}</dt>
            <dd className="break-words text-slate-700">{formatSummaryValue(key, value)}</dd>
          </div>
        ))}
        {entries.length > 8 && <p className="text-xs text-slate-400">另有 {entries.length - 8} 项</p>}
      </dl>
    </div>
  );
}

function summaryLabel(key: string): string {
  return summaryLabels[key] ?? key;
}

function formatSummaryValue(key: string, value: unknown): string {
  if (key === "action" && typeof value === "string") {
    return actionLabels[value] ?? value;
  }
  if (typeof value === "boolean") {
    return value ? "是" : "否";
  }
  if (typeof value === "number") {
    return key.endsWith("_percent") ? `${value}%` : String(value);
  }
  if (typeof value === "string") {
    return value;
  }
  if (Array.isArray(value)) {
    return value.length === 0 ? "无" : value.map((item) => formatNestedValue(item)).join("、");
  }
  if (typeof value === "object" && value !== null) {
    return Object.entries(value)
      .map(([nestedKey, nestedValue]) => `${summaryLabel(nestedKey)}: ${formatNestedValue(nestedValue)}`)
      .join("；");
  }
  return String(value);
}

function formatNestedValue(value: unknown): string {
  if (typeof value === "boolean") {
    return value ? "是" : "否";
  }
  if (typeof value === "string" || typeof value === "number") {
    return String(value);
  }
  if (value === null || value === undefined) {
    return "无";
  }
  return JSON.stringify(value);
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
