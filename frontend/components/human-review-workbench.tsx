"use client";

import { AlertTriangle, CheckCircle2, ClipboardCheck, FilePenLine, History, Loader2, RotateCcw, ShieldAlert } from "lucide-react";
import { useRouter } from "next/navigation";
import type { ChangeEvent, ReactNode, SelectHTMLAttributes } from "react";
import { useEffect, useMemo, useState } from "react";

import { applyHumanReview, translateApiErrorMessage } from "../lib/api-client";
import { humanReviewRevisionModeLabel, humanReviewStatusBadgeClass, humanReviewStatusLabel } from "../lib/status";
import type {
  DraftClaim,
  DraftSection,
  HumanReviewApplyResult,
  HumanReviewRevision,
  HumanReviewRevisionMode,
  QualityReview,
  QualityReviewFinding,
  QualityReviewRunResult,
  ResearchReportDraft
} from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Textarea } from "./ui/textarea";

type ClaimDraft = DraftClaim & { included: boolean };

type HumanReviewWorkbenchProps = {
  taskId: string;
  draft: ResearchReportDraft | null;
  qualityReviewResult: QualityReviewRunResult | null;
  initialResult: HumanReviewApplyResult | null;
  initialHistory: HumanReviewRevision[];
  canApply: boolean;
};

const revisionModes: HumanReviewRevisionMode[] = ["section_rerun", "manual_edit", "mixed"];

export function HumanReviewWorkbench({ taskId, draft, qualityReviewResult, initialResult, initialHistory, canApply }: HumanReviewWorkbenchProps) {
  const router = useRouter();
  const qualityReview = qualityReviewResult?.review ?? null;
  const initialSectionId = useMemo(() => recommendSectionId(draft, qualityReview), [draft, qualityReview]);
  const [result, setResult] = useState<HumanReviewApplyResult | null>(initialResult);
  const [history, setHistory] = useState<HumanReviewRevision[]>(initialHistory);
  const [selectedSectionId, setSelectedSectionId] = useState(initialSectionId);
  const [revisionMode, setRevisionMode] = useState<HumanReviewRevisionMode>("section_rerun");
  const [instruction, setInstruction] = useState("按质量门禁处理无证据、弱证据和来源不可复查问题。");
  const [replacementSummary, setReplacementSummary] = useState("");
  const [clearMissingNote, setClearMissingNote] = useState(true);
  const [claimDrafts, setClaimDrafts] = useState<ClaimDraft[]>(() => seedClaimDrafts(findSection(draft, initialSectionId)));
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const selectedSection = useMemo(() => findSection(draft, selectedSectionId), [draft, selectedSectionId]);
  const selectedFindings = useMemo(() => filterFindings(qualityReview, selectedSectionId), [qualityReview, selectedSectionId]);
  const blockerCount = selectedFindings.filter((finding) => finding.severity === "blocker").length;
  const warningCount = selectedFindings.filter((finding) => finding.severity === "warning").length;
  const latestRevision = result?.revision ?? history[0] ?? null;

  useEffect(() => {
    setSelectedSectionId(initialSectionId);
    setClaimDrafts(seedClaimDrafts(findSection(draft, initialSectionId)));
    setReplacementSummary(findSection(draft, initialSectionId)?.summary ?? "");
  }, [draft, initialSectionId]);

  function changeSection(event: ChangeEvent<HTMLSelectElement>) {
    const nextSectionId = event.target.value;
    const nextSection = findSection(draft, nextSectionId);
    setSelectedSectionId(nextSectionId);
    setClaimDrafts(seedClaimDrafts(nextSection));
    setReplacementSummary(nextSection?.summary ?? "");
  }

  function updateClaim(index: number, patch: Partial<ClaimDraft>) {
    setClaimDrafts((current) => current.map((claim, claimIndex) => (claimIndex === index ? { ...claim, ...patch } : claim)));
  }

  async function submitRevision() {
    if (!draft || !selectedSection) {
      setErrorMessage("请先生成报告初稿，再提交人审修订。");
      return;
    }
    if (!canApply) {
      setErrorMessage("共享工作区尚未就绪，暂不能提交人审修订。");
      return;
    }
    if (!instruction.trim()) {
      setErrorMessage("请填写修订意见。");
      return;
    }

    setPending(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      const nextResult = await applyHumanReview(taskId, draft.draft_id, {
        reviewer_id: "local-user",
        revision_mode: revisionMode,
        section_id: selectedSection.section_id,
        instruction: instruction.trim(),
        quality_review_id: qualityReview?.review_id ?? null,
        replacement_summary: revisionMode === "section_rerun" ? null : replacementSummary.trim() || selectedSection.summary,
        replacement_claims: revisionMode === "section_rerun" ? null : claimDrafts.filter((claim) => claim.included).map(stripClaimDraft),
        clear_missing_evidence_note: clearMissingNote,
        created_by: "local-user"
      });
      setResult(nextResult);
      setHistory((current) => [nextResult.revision, ...current.filter((item) => item.revision_id !== nextResult.revision.revision_id)]);
      setMessage(`已生成人审修订稿 v${nextResult.draft.version}。`);
      router.refresh();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "人审修订失败，请稍后重试。");
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-4">
        <Stat label="人审状态" value={latestRevision ? humanReviewStatusLabel(latestRevision.status) : "未修订"} icon={<ClipboardCheck className="size-4" />} />
        <Stat label="结果版本" value={result?.draft.version ?? readResultVersion(latestRevision) ?? "-"} tone="emerald" icon={<FilePenLine className="size-4" />} />
        <Stat label="阻断问题" value={blockerCount} tone="red" icon={<ShieldAlert className="size-4" />} />
        <Stat label="警告问题" value={warningCount} tone="amber" icon={<AlertTriangle className="size-4" />} />
      </section>

      <section className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">人审修订</h2>
            <p className="mt-1 text-xs text-slate-500">LeadWriter 修订记录，生成新版报告草稿后需重新运行引用溯源和质量门禁。</p>
          </div>
          <Badge className={latestRevision ? humanReviewStatusBadgeClass(latestRevision.status) : "bg-slate-100 text-slate-500"}>
            {latestRevision ? humanReviewStatusLabel(latestRevision.status) : "未提交"}
          </Badge>
        </div>

        <div className="grid gap-4 px-5 py-5 lg:grid-cols-[180px_160px_minmax(0,1fr)]">
          <Field label="章节">
            <Select value={selectedSectionId} onChange={changeSection} disabled={pending || !draft}>
              {(draft?.sections ?? []).map((section) => (
                <option key={section.section_id} value={section.section_id}>
                  {section.title}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="方式">
            <Select value={revisionMode} onChange={(event) => setRevisionMode(event.target.value as HumanReviewRevisionMode)} disabled={pending}>
              {revisionModes.map((mode) => (
                <option key={mode} value={mode}>
                  {humanReviewRevisionModeLabel(mode)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="修订意见">
            <Input value={instruction} onChange={(event) => setInstruction(event.target.value)} disabled={pending} />
          </Field>
        </div>

        {revisionMode !== "section_rerun" && (
          <div className="space-y-4 border-t border-slate-100 px-5 py-5">
            <Field label="替换摘要">
              <Textarea value={replacementSummary} onChange={(event) => setReplacementSummary(event.target.value)} disabled={pending} />
            </Field>
            <ManualClaimsEditor claims={claimDrafts} pending={pending} onChange={updateClaim} />
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-5">
          <label className="flex h-10 items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 text-sm text-slate-700">
            <input
              type="checkbox"
              className="size-4 rounded border-slate-300 text-indigo-600"
              checked={clearMissingNote}
              disabled={pending}
              onChange={(event) => setClearMissingNote(event.target.checked)}
            />
            清除已处理补证标记
          </label>
          <Button className="gap-2 bg-blue-600 hover:bg-blue-700" disabled={pending || !draft || !canApply} onClick={submitRevision}>
            {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <RotateCcw className="size-4" />}
            应用人审修订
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

      <SelectedFindings findings={selectedFindings} />
      <RevisionHistory history={history} />
    </section>
  );
}

function ManualClaimsEditor({
  claims,
  pending,
  onChange
}: {
  claims: ClaimDraft[];
  pending: boolean;
  onChange: (index: number, patch: Partial<ClaimDraft>) => void;
}) {
  if (claims.length === 0) {
    return <section className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 py-6 text-center text-sm text-slate-400">暂无可改写 Claim</section>;
  }

  return (
    <section className="grid gap-3">
      {claims.map((claim, index) => (
        <article key={claim.claim_id} className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
              <input
                type="checkbox"
                className="size-4 rounded border-slate-300 text-indigo-600"
                checked={claim.included}
                disabled={pending}
                onChange={(event) => onChange(index, { included: event.target.checked })}
              />
              {claim.claim_id}
            </label>
            <div className="flex items-center gap-2">
              <Badge className={claim.status === "supported" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}>
                {claim.status === "supported" ? "已支撑" : "需复核"}
              </Badge>
              <Input
                className="h-8 w-20"
                type="number"
                min={0}
                max={95}
                value={claim.confidence}
                disabled={pending || !claim.included}
                onChange={(event) => onChange(index, { confidence: Number(event.target.value) })}
              />
            </div>
          </div>
          <Textarea
            className="mt-3 min-h-20"
            value={claim.claim_text}
            disabled={pending || !claim.included}
            onChange={(event) => onChange(index, { claim_text: event.target.value })}
          />
        </article>
      ))}
    </section>
  );
}

function SelectedFindings({ findings }: { findings: QualityReviewFinding[] }) {
  if (findings.length === 0) {
    return null;
  }

  return (
    <section className="overflow-hidden rounded-lg border border-slate-200 bg-white">
      <div className="flex items-center gap-2 border-b border-slate-100 px-5 py-4">
        <ShieldAlert className="size-4 text-slate-500" />
        <h2 className="text-sm font-semibold text-slate-900">本章门禁问题</h2>
      </div>
      <div className="divide-y divide-slate-100">
        {findings.map((finding) => (
          <article key={finding.finding_id} className="px-5 py-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge className={finding.severity === "blocker" ? "bg-red-50 text-red-700" : "bg-amber-50 text-amber-700"}>
                {finding.severity === "blocker" ? "阻断" : "警告"}
              </Badge>
              {finding.claim_id && <span className="font-mono text-xs text-slate-400">{finding.claim_id}</span>}
              {finding.citation_label && <span className="font-mono text-xs text-slate-400">{finding.citation_label}</span>}
            </div>
            <p className="mt-2 text-sm leading-6 text-slate-900">{finding.claim_text}</p>
            <p className="mt-2 text-xs leading-5 text-slate-500">{finding.recommendation}</p>
          </article>
        ))}
      </div>
    </section>
  );
}

function RevisionHistory({ history }: { history: HumanReviewRevision[] }) {
  if (history.length === 0) {
    return <section className="rounded-lg border border-dashed border-slate-200 bg-white px-5 py-10 text-center text-sm text-slate-400">暂无人审修订记录</section>;
  }

  return (
    <section className="overflow-hidden rounded-lg border border-slate-200 bg-white">
      <div className="flex items-center gap-2 border-b border-slate-100 px-5 py-4">
        <History className="size-4 text-slate-500" />
        <h2 className="text-sm font-semibold text-slate-900">修订历史</h2>
      </div>
      <div className="divide-y divide-slate-100">
        {history.map((revision) => (
          <article key={revision.revision_id} className="px-5 py-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge className={humanReviewStatusBadgeClass(revision.status)}>{humanReviewStatusLabel(revision.status)}</Badge>
                <span className="text-sm font-semibold text-slate-900">{humanReviewRevisionModeLabel(revision.revision_mode)}</span>
                <span className="font-mono text-xs text-slate-400">{revision.section_id}</span>
              </div>
              <span className="text-xs text-slate-400">v{readResultVersion(revision) ?? "-"}</span>
            </div>
            <p className="mt-2 text-sm leading-6 text-slate-600">{revision.change_summary}</p>
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-400">
              <CheckCircle2 className="size-3.5" />
              <span>{new Date(revision.created_at).toLocaleString("zh-CN")}</span>
              <span>{revision.reviewer_id}</span>
            </div>
          </article>
        ))}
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
  tone?: "slate" | "emerald" | "amber" | "red";
  icon: ReactNode;
}) {
  const colorClass = {
    slate: "text-slate-900",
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

function recommendSectionId(draft: ResearchReportDraft | null, review: QualityReview | null): string {
  if (review) {
    const blockedSection = review.section_reviews.find((section) => section.missing_evidence_count > 0 || section.source_unavailable_count > 0);
    if (blockedSection) {
      return blockedSection.section_id;
    }
    const findingSection = review.findings.find((finding) => finding.section_id)?.section_id;
    if (findingSection) {
      return findingSection;
    }
  }
  return draft?.sections.find((section) => section.status === "needs_evidence")?.section_id ?? draft?.sections[0]?.section_id ?? "";
}

function findSection(draft: ResearchReportDraft | null, sectionId: string): DraftSection | null {
  return draft?.sections.find((section) => section.section_id === sectionId) ?? null;
}

function filterFindings(review: QualityReview | null, sectionId: string): QualityReviewFinding[] {
  return (review?.findings ?? []).filter((finding) => finding.section_id === sectionId);
}

function seedClaimDrafts(section: DraftSection | null): ClaimDraft[] {
  return (section?.claims ?? []).map((claim) => ({ ...claim, included: claim.evidence_ids.length > 0 }));
}

function stripClaimDraft(claim: ClaimDraft): DraftClaim {
  return {
    claim_id: claim.claim_id,
    claim_type: claim.claim_type,
    claim_text: claim.claim_text,
    confidence: claim.confidence,
    status: claim.status,
    evidence_ids: claim.evidence_ids
  };
}

function readResultVersion(revision: HumanReviewRevision | null): number | null {
  const value = revision?.metadata?.result_draft_version;
  return typeof value === "number" ? value : null;
}
