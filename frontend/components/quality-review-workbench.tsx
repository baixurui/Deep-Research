"use client";

import { AlertTriangle, BadgeCheck, Gauge, ListChecks, Loader2, RefreshCw, ShieldAlert, ShieldCheck, XCircle } from "lucide-react";
import type { ReactNode } from "react";
import { useMemo, useState } from "react";

import { runQualityReview, translateApiErrorMessage } from "../lib/api-client";
import { EVIDENCE_MAP_REFRESH_EVENT } from "../lib/client-events";
import { qualityReviewStatusBadgeClass, qualityReviewStatusLabel } from "../lib/status";
import type { QualityReview, QualityReviewCheck, QualityReviewFinding, QualityReviewRunResult, QualitySectionReview, ResearchReportDraft } from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";

type QualityReviewWorkbenchProps = {
  taskId: string;
  draft: ResearchReportDraft | null;
  initialResult: QualityReviewRunResult | null;
  canReview: boolean;
};

export function QualityReviewWorkbench({ taskId, draft, initialResult, canReview }: QualityReviewWorkbenchProps) {
  const [result, setResult] = useState<QualityReviewRunResult | null>(initialResult);
  const [force, setForce] = useState(false);
  const [autoTrace, setAutoTrace] = useState(true);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const review = result?.review ?? null;
  const blockerFindings = useMemo(() => (review?.findings ?? []).filter((finding) => finding.severity === "blocker"), [review]);
  const warningFindings = useMemo(() => (review?.findings ?? []).filter((finding) => finding.severity === "warning"), [review]);

  async function runReview() {
    if (!draft) {
      setErrorMessage("请先生成报告初稿，再运行质量门禁。");
      return;
    }
    if (!canReview) {
      setErrorMessage("共享工作区尚未就绪，暂不能运行质量门禁。");
      return;
    }

    setPending(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const nextResult = await runQualityReview(taskId, draft.draft_id, { force, auto_trace: autoTrace, created_by: "local-user" });
      setResult(nextResult);
      setMessage(nextResult.created ? "已完成质量门禁。" : "审核输入未变化，沿用现有门禁记录。");
      window.dispatchEvent(new CustomEvent(EVIDENCE_MAP_REFRESH_EVENT, { detail: { taskId, draftId: draft.draft_id } }));
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "质量门禁运行失败，请稍后重试。");
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-4">
        <Stat label="门禁状态" value={review ? qualityReviewStatusLabel(review.status) : "未运行"} tone={reviewStatusTone(review)} icon={reviewStatusIcon(review)} />
        <Stat label="综合评分" value={review ? review.score : 0} tone={scoreTone(review?.score ?? 0)} icon={<Gauge className="size-4" />} />
        <Stat label="阻断项" value={review?.blocker_count ?? 0} tone="red" icon={<XCircle className="size-4" />} />
        <Stat label="警告项" value={review?.warning_count ?? 0} tone="amber" icon={<AlertTriangle className="size-4" />} />
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">质量门禁</h2>
            <p className="mt-1 text-xs text-slate-500">CriticMaster 审核记录，消费引用溯源并产出阻断项、警告项和修订动作。</p>
          </div>
          <Badge className={review ? qualityReviewStatusBadgeClass(review.status) : "bg-slate-100 text-slate-500"}>
            {review ? qualityReviewStatusLabel(review.status) : "未运行"}
          </Badge>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-5">
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex h-10 items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 text-sm text-slate-700">
              <input
                type="checkbox"
                className="size-4 rounded border-slate-300 text-indigo-600"
                checked={autoTrace}
                disabled={pending}
                onChange={(event) => setAutoTrace(event.target.checked)}
              />
              自动补全引用溯源
            </label>
            <label className="flex h-10 items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 text-sm text-slate-700">
              <input
                type="checkbox"
                className="size-4 rounded border-slate-300 text-indigo-600"
                checked={force}
                disabled={pending}
                onChange={(event) => setForce(event.target.checked)}
              />
              重新运行
            </label>
          </div>
          <Button className="gap-2 bg-emerald-600 hover:bg-emerald-700" disabled={pending || !draft || !canReview} onClick={runReview}>
            {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : force ? <RefreshCw className="size-4" /> : <ShieldCheck className="size-4" />}
            运行质量门禁
          </Button>
        </div>

        {(message || errorMessage || review) && (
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
            {review && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-4">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className={qualityReviewStatusBadgeClass(review.status)}>{qualityReviewStatusLabel(review.status)}</Badge>
                  <span className="text-sm font-semibold text-slate-900">门禁结论</span>
                </div>
                <p className="mt-3 text-sm leading-6 text-slate-600">{review.decision_reason}</p>
                <div className="mt-4 grid gap-3 text-xs text-slate-500 sm:grid-cols-3">
                  <Info label="引用覆盖率" value={`${review.citation_coverage_percent}%`} />
                  <Info label="直接支撑率" value={`${review.direct_support_percent}%`} />
                  <Info label="弱证据占比" value={`${review.weak_support_percent}%`} />
                </div>
              </div>
            )}
          </div>
        )}
      </section>

      {review ? (
        <>
          <ReviewChecks checks={review.checks} />
          <RequiredActions actions={review.required_actions} />
          <Findings title="阻断与警告" blockers={blockerFindings} warnings={warningFindings} />
          <SectionReviews sections={review.section_reviews} />
        </>
      ) : (
        <section className="rounded-xl border border-dashed border-slate-200 bg-white px-5 py-10 text-center text-sm text-slate-400">暂无质量门禁记录</section>
      )}
    </section>
  );
}

function ReviewChecks({ checks }: { checks: QualityReviewCheck[] }) {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex items-center gap-2 border-b border-slate-100 px-5 py-4">
        <ListChecks className="size-4 text-slate-500" />
        <h2 className="text-sm font-semibold text-slate-900">规则检查</h2>
      </div>
      <div className="divide-y divide-slate-100">
        {checks.map((check) => (
          <article key={check.check_id} className="px-5 py-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge className={checkBadgeClass(check)}>{checkStatusLabel(check.status)}</Badge>
                <span className="text-sm font-semibold text-slate-900">{check.name}</span>
              </div>
              {check.value !== undefined && check.threshold !== undefined && (
                <span className="font-mono text-xs text-slate-400">
                  {check.value}% / {check.threshold}%
                </span>
              )}
            </div>
            <p className="mt-2 text-xs leading-5 text-slate-500">{check.detail}</p>
            {check.status !== "passed" && <p className="mt-2 text-xs leading-5 text-slate-700">{check.recommendation}</p>}
          </article>
        ))}
      </div>
    </section>
  );
}

function RequiredActions({ actions }: { actions: QualityReview["required_actions"] }) {
  if (actions.length === 0) {
    return null;
  }

  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="border-b border-slate-100 px-5 py-4">
        <h2 className="text-sm font-semibold text-slate-900">修订动作</h2>
      </div>
      <div className="grid gap-3 p-5 md:grid-cols-2">
        {actions.map((action) => (
          <article key={action.action_id} className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-semibold text-slate-500">{action.action_id}</span>
              <Badge className={severityBadgeClass(action.severity)}>{severityLabel(action.severity)}</Badge>
            </div>
            <h3 className="mt-3 text-sm font-semibold text-slate-900">{action.title}</h3>
            <p className="mt-2 text-xs leading-5 text-slate-500">{action.description}</p>
          </article>
        ))}
      </div>
    </section>
  );
}

function Findings({ title, blockers, warnings }: { title: string; blockers: QualityReviewFinding[]; warnings: QualityReviewFinding[] }) {
  const findings = [...blockers, ...warnings];
  if (findings.length === 0) {
    return null;
  }

  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
        <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
        <div className="flex items-center gap-2">
          <Badge className="bg-red-50 text-red-700">{blockers.length} 个阻断</Badge>
          <Badge className="bg-amber-50 text-amber-700">{warnings.length} 个警告</Badge>
        </div>
      </div>
      <div className="divide-y divide-slate-100">
        {findings.map((finding) => (
          <article key={finding.finding_id} className="px-5 py-5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge className={severityBadgeClass(finding.severity)}>{severityLabel(finding.severity)}</Badge>
              {finding.citation_label && <span className="font-mono text-xs text-slate-400">{finding.citation_label}</span>}
              {finding.claim_id && <span className="font-mono text-xs text-slate-400">{finding.claim_id}</span>}
              <span className="text-xs text-slate-400">{finding.section_title ?? "未知章节"}</span>
            </div>
            <p className="mt-3 text-sm leading-6 text-slate-900">{finding.claim_text}</p>
            <p className="mt-2 text-xs leading-5 text-slate-500">{finding.reason}</p>
            <p className="mt-2 text-xs leading-5 text-slate-700">{finding.recommendation}</p>
            <div className="mt-3 grid gap-2 text-xs text-slate-500 sm:grid-cols-2">
              <Info label="来源" value={finding.source_name ?? "无来源"} />
              <Info label="位置" value={finding.source_location ?? "无原文位置"} />
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function SectionReviews({ sections }: { sections: QualitySectionReview[] }) {
  if (sections.length === 0) {
    return null;
  }

  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="border-b border-slate-100 px-5 py-4">
        <h2 className="text-sm font-semibold text-slate-900">章节审核</h2>
      </div>
      <div className="grid gap-3 p-5 md:grid-cols-2">
        {sections.map((section) => (
          <article key={section.section_id} className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-sm font-semibold text-slate-900">{section.section_title}</h3>
              <Badge className={section.missing_evidence_count || section.source_unavailable_count ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-700"}>
                {section.missing_evidence_count || section.source_unavailable_count ? "需处理" : "已覆盖"}
              </Badge>
            </div>
            <div className="mt-4 grid grid-cols-4 gap-2 text-xs text-slate-500">
              <Metric label="Claim" value={section.claim_count} />
              <Metric label="引用" value={section.citation_count} />
              <Metric label="弱证据" value={section.weak_support_count} />
              <Metric label="无证据" value={section.missing_evidence_count + section.source_unavailable_count} />
            </div>
            {section.needs_evidence_note && <p className="mt-3 text-xs leading-5 text-amber-700">{section.needs_evidence_note}</p>}
          </article>
        ))}
      </div>
    </section>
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

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-slate-400">{label}</p>
      <p className="mt-1 break-all text-slate-700">{value}</p>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <p className="font-mono text-base font-semibold text-slate-900">{value}</p>
      <p className="mt-1 text-slate-400">{label}</p>
    </div>
  );
}

function reviewStatusTone(review: QualityReview | null): "slate" | "emerald" | "amber" | "red" {
  if (!review) {
    return "slate";
  }
  if (review.status === "passed") {
    return "emerald";
  }
  if (review.status === "needs_revision") {
    return "amber";
  }
  return "red";
}

function scoreTone(score: number): "slate" | "emerald" | "amber" | "red" {
  if (score >= 85) {
    return "emerald";
  }
  if (score >= 70) {
    return "amber";
  }
  return "red";
}

function reviewStatusIcon(review: QualityReview | null) {
  if (!review) {
    return <ShieldAlert className="size-4" />;
  }
  if (review.status === "passed") {
    return <BadgeCheck className="size-4" />;
  }
  if (review.status === "needs_revision") {
    return <AlertTriangle className="size-4" />;
  }
  return <XCircle className="size-4" />;
}

function checkStatusLabel(status: QualityReviewCheck["status"]): string {
  return {
    passed: "通过",
    warning: "警告",
    failed: "失败"
  }[status];
}

function checkBadgeClass(check: QualityReviewCheck): string {
  if (check.status === "passed") {
    return "bg-emerald-50 text-emerald-700";
  }
  return check.severity === "blocker" ? "bg-red-50 text-red-700" : "bg-amber-50 text-amber-700";
}

function severityLabel(severity: "warning" | "blocker"): string {
  return severity === "blocker" ? "阻断" : "警告";
}

function severityBadgeClass(severity: "warning" | "blocker"): string {
  return severity === "blocker" ? "bg-red-50 text-red-700" : "bg-amber-50 text-amber-700";
}
