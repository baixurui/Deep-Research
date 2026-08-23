"use client";

import { AlertTriangle, FileSearch, Link2, Loader2, RefreshCw, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { useMemo, useState } from "react";

import { traceDraftCitations, translateApiErrorMessage } from "../lib/api-client";
import { EVIDENCE_MAP_REFRESH_EVENT } from "../lib/client-events";
import { citationSupportStatusBadgeClass, citationSupportStatusLabel } from "../lib/status";
import type { CitationTrace, CitationTraceGenerationResult, ResearchReportDraft } from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";

type CitationTraceWorkbenchProps = {
  taskId: string;
  draft: ResearchReportDraft | null;
  initialResult: CitationTraceGenerationResult | null;
  canTrace: boolean;
};

export function CitationTraceWorkbench({ taskId, draft, initialResult, canTrace }: CitationTraceWorkbenchProps) {
  const [result, setResult] = useState<CitationTraceGenerationResult | null>(initialResult);
  const [force, setForce] = useState(false);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const traces = useMemo(() => result?.traces ?? [], [result?.traces]);
  const groups = useMemo(() => groupTracesByClaim(traces), [traces]);

  async function runTrace() {
    if (!draft) {
      setErrorMessage("请先生成报告初稿，再生成引用溯源。");
      return;
    }
    if (!canTrace) {
      setErrorMessage("共享工作区尚未就绪，暂不能生成引用溯源。");
      return;
    }

    setPending(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const nextResult = await traceDraftCitations(taskId, draft.draft_id, { force, created_by: "local-user" });
      setResult(nextResult);
      setMessage(nextResult.created ? "已生成引用溯源。" : "引用输入未变化，沿用现有溯源结果。");
      window.dispatchEvent(new CustomEvent(EVIDENCE_MAP_REFRESH_EVENT, { detail: { taskId, draftId: draft.draft_id } }));
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "引用溯源生成失败，请稍后重试。");
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-4">
        <Stat label="引用覆盖率" value={result ? `${result.citation_coverage_percent}%` : "0%"} icon={<Link2 className="size-4" />} />
        <Stat label="直接支撑率" value={result ? `${result.direct_support_percent}%` : "0%"} tone="emerald" icon={<ShieldCheck className="size-4" />} />
        <Stat label="弱证据" value={result?.weak_support_count ?? 0} tone="amber" icon={<AlertTriangle className="size-4" />} />
        <Stat label="无证据" value={(result?.missing_evidence_count ?? 0) + (result?.source_unavailable_count ?? 0)} tone="red" icon={<FileSearch className="size-4" />} />
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">引用溯源</h2>
            <p className="mt-1 text-xs text-slate-500">Claim 级引用链，回跳到 Evidence、来源卡片和原文位置。</p>
          </div>
          <Badge className={result ? "bg-indigo-50 text-indigo-700" : "bg-slate-100 text-slate-500"}>{result ? `${result.citation_count} 条引用` : "未生成"}</Badge>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-5">
          <label className="flex h-10 items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 text-sm text-slate-700">
            <input
              type="checkbox"
              className="size-4 rounded border-slate-300 text-indigo-600"
              checked={force}
              disabled={pending}
              onChange={(event) => setForce(event.target.checked)}
            />
            重新生成
          </label>
          <Button className="gap-2 bg-indigo-600 hover:bg-indigo-700" disabled={pending || !draft || !canTrace} onClick={runTrace}>
            {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : force ? <RefreshCw className="size-4" /> : <Link2 className="size-4" />}
            生成引用溯源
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

      {groups.length > 0 ? (
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
          <div className="border-b border-slate-100 px-5 py-4">
            <h2 className="text-sm font-semibold text-slate-900">Claim-Evidence 溯源表</h2>
          </div>
          <div className="divide-y divide-slate-100">
            {groups.map((group) => (
              <ClaimTraceGroup key={group.claimId} traces={group.traces} />
            ))}
          </div>
        </section>
      ) : (
        <section className="rounded-xl border border-dashed border-slate-200 bg-white px-5 py-10 text-center text-sm text-slate-400">暂无引用溯源</section>
      )}
    </section>
  );
}

function ClaimTraceGroup({ traces }: { traces: CitationTrace[] }) {
  const first = traces[0];
  return (
    <article className="px-5 py-5">
      <div className="flex flex-wrap items-center gap-2">
        <Badge className="bg-slate-100 text-slate-600">{first.section_title}</Badge>
        <span className="font-mono text-xs text-slate-400">{first.claim_id}</span>
      </div>
      <p className="mt-3 text-sm leading-6 text-slate-900">{first.claim_text}</p>
      <div className="mt-4 grid gap-3">
        {traces.map((trace) => (
          <CitationCard key={trace.citation_id} trace={trace} />
        ))}
      </div>
    </article>
  );
}

function CitationCard({ trace }: { trace: CitationTrace }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs font-semibold text-slate-500">{trace.citation_label}</span>
          <Badge className={citationSupportStatusBadgeClass(trace.support_status)}>{citationSupportStatusLabel(trace.support_status)}</Badge>
          <span className="text-xs text-slate-400">支撑分 {trace.support_score}</span>
        </div>
        <span className="text-xs text-slate-400">{trace.source_location ?? "无原文位置"}</span>
      </div>
      <p className="mt-3 text-xs leading-5 text-slate-500">{trace.support_reason}</p>
      {trace.quote_excerpt && <blockquote className="mt-3 border-l-2 border-slate-300 pl-3 text-sm leading-6 text-slate-700">{trace.quote_excerpt}</blockquote>}
      <div className="mt-3 grid gap-2 text-xs text-slate-500 sm:grid-cols-2">
        <Info label="来源" value={trace.source_name ?? "无来源"} />
        <Info label="Evidence" value={trace.evidence_id ?? "未绑定"} mono />
        {trace.source_url && (
          <a className="sm:col-span-2 break-all font-medium text-indigo-700 hover:text-indigo-900" href={trace.source_url} target="_blank" rel="noreferrer">
            {trace.source_url}
          </a>
        )}
      </div>
    </div>
  );
}

function Stat({ label, value, tone = "slate", icon }: { label: string; value: number | string; tone?: "slate" | "emerald" | "amber" | "red"; icon: ReactNode }) {
  const colorClass = {
    slate: "text-slate-900",
    emerald: "text-emerald-700",
    amber: "text-amber-700",
    red: "text-red-700"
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

function Info({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div>
      <p className="text-slate-400">{label}</p>
      <p className={`mt-1 break-all text-slate-700 ${mono ? "font-mono" : ""}`}>{value}</p>
    </div>
  );
}

function groupTracesByClaim(traces: CitationTrace[]): Array<{ claimId: string; traces: CitationTrace[] }> {
  const groups = new Map<string, CitationTrace[]>();
  for (const trace of traces) {
    const items = groups.get(trace.claim_id) ?? [];
    items.push(trace);
    groups.set(trace.claim_id, items);
  }
  return [...groups.entries()].map(([claimId, items]) => ({ claimId, traces: items }));
}
