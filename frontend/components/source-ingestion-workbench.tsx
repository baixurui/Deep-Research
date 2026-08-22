"use client";

import { AlertTriangle, FileUp, Globe2, Layers3, LinkIcon, Loader2, ShieldCheck } from "lucide-react";
import type { FormEvent, ReactNode, SelectHTMLAttributes } from "react";
import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { ingestSourceBatch, ingestSourceUrl, translateApiErrorMessage, uploadSourceFile } from "../lib/api-client";
import {
  licenseStatusLabel,
  sourceStatusBadgeClass,
  sourceStatusLabel,
  sourceTierLabel,
  sourceTypeLabel
} from "../lib/status";
import type {
  LicenseStatus,
  ResearchSource,
  SourceIngestionResult,
  SourcePolicyRead,
  SourceTier,
  SourceType,
  SourceUrlCreateInput
} from "../lib/types";
import { Badge } from "./ui/badge";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Textarea } from "./ui/textarea";

type Mode = "url" | "batch" | "file";

type SourceIngestionWorkbenchProps = {
  taskId: string;
  canIngest: boolean;
  initialSources: ResearchSource[];
  policy: SourcePolicyRead;
  onSourcesChanged?: (sources: ResearchSource[]) => void;
};

const urlLicenseOptions: LicenseStatus[] = ["public", "authorized", "unknown"];
const fileLicenseOptions: LicenseStatus[] = ["user_uploaded", "authorized"];
const tierOptions: SourceTier[] = ["tier_1", "tier_2", "tier_3", "tier_4"];

export function SourceIngestionWorkbench({ taskId, canIngest, initialSources, policy, onSourcesChanged }: SourceIngestionWorkbenchProps) {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("url");
  const [sources, setSources] = useState<ResearchSource[]>(initialSources);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const stats = useMemo(() => summarizeSources(sources), [sources]);
  const failures = sources.filter((source) => source.status === "blocked" || source.status === "failed");

  function applyResults(results: SourceIngestionResult[]) {
    const incoming = results.map((result) => result.source);
    setSources((current) => {
      const next = mergeSources(current, incoming);
      onSourcesChanged?.(next);
      return next;
    });
    const duplicateCount = results.filter((result) => result.duplicate_of_source_id).length;
    const readyCount = results.filter((result) => result.source.status === "ready").length;
    const blockedCount = results.filter((result) => result.source.status === "blocked" || result.source.status === "failed").length;
    const parts = [`接入 ${results.length} 条`];
    if (readyCount) {
      parts.push(`${readyCount} 条可用`);
    }
    if (duplicateCount) {
      parts.push(`${duplicateCount} 条重复合并`);
    }
    if (blockedCount) {
      parts.push(`${blockedCount} 条需处理`);
    }
    setMessage(parts.join("，"));
    router.refresh();
  }

  async function submitUrl(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    const payload = buildUrlPayload(formData, policy);
    await runSubmission(async () => {
      const result = await ingestSourceUrl(taskId, payload);
      applyResults([result]);
    });
  }

  async function submitBatch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    const urls = readString(formData, "batch_urls")
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
    if (urls.length === 0) {
      setErrorMessage("请至少填写 1 个 URL。");
      return;
    }
    const basePayload = buildUrlPayload(formData);
    await runSubmission(async () => {
      const result = await ingestSourceBatch(
        taskId,
        urls.map((url) => ({ ...basePayload, source_url: url, source_name: null, publisher: null }))
      );
      applyResults(result.results);
    });
  }

  async function submitFiles(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    const files = formData.getAll("files").filter((value): value is File => value instanceof File && value.size > 0);
    if (files.length === 0) {
      setErrorMessage("请选择要接入的文件。");
      return;
    }
    if (formData.get("authorization_confirmed") !== "on") {
      setErrorMessage("请先确认上传资料已获得使用授权。");
      return;
    }

    await runSubmission(async () => {
      const results: SourceIngestionResult[] = [];
      for (const file of files) {
        const uploadData = new FormData();
        uploadData.append("file", file);
        uploadData.append("source_name", readString(formData, "file_source_name") || file.name);
        appendOptional(uploadData, "publisher", readString(formData, "file_publisher"));
        appendOptional(uploadData, "published_at", toIsoDateTime(readString(formData, "file_published_at")));
        uploadData.append("license_status", readString(formData, "file_license_status"));
        uploadData.append("tier", readString(formData, "file_tier"));
        appendOptional(uploadData, "description", readString(formData, "file_description"));
        uploadData.append("created_by", "local-user");
        uploadData.append("authorization_confirmed", "true");
        results.push(await uploadSourceFile(taskId, uploadData));
      }
      applyResults(results);
    });
  }

  async function runSubmission(action: () => Promise<void>) {
    setPending(true);
    setMessage(null);
    setErrorMessage(null);
    try {
      await action();
    } catch (error) {
      setErrorMessage(error instanceof Error ? translateApiErrorMessage(error.message) : "资料接入失败，请检查来源后重试。");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-4">
        <Stat label="来源总数" value={stats.total} />
        <Stat label="可用来源" value={stats.ready} tone="emerald" />
        <Stat label="拦截/失败" value={stats.failed} tone="red" />
        <Stat label="重复合并" value={stats.duplicates} tone="blue" />
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">资料接入</h2>
            <p className="mt-1 text-xs text-slate-500">支持指定 URL、白名单来源和授权文件。</p>
          </div>
          <div className="inline-grid grid-cols-3 overflow-hidden rounded-md border border-slate-200 bg-slate-50 p-0.5">
            <ModeButton active={mode === "url"} disabled={pending} onClick={() => setMode("url")} icon={<LinkIcon className="size-4" />}>
              URL
            </ModeButton>
            <ModeButton active={mode === "batch"} disabled={pending} onClick={() => setMode("batch")} icon={<Layers3 className="size-4" />}>
              批量
            </ModeButton>
            <ModeButton active={mode === "file"} disabled={pending} onClick={() => setMode("file")} icon={<FileUp className="size-4" />}>
              文件
            </ModeButton>
          </div>
        </div>

        <div className="px-5 py-5">
          {!canIngest ? (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">当前任务暂不能接入资料，请先处理页面上方的阶段状态。</div>
          ) : mode === "url" ? (
            <UrlForm policy={policy} pending={pending} onSubmit={submitUrl} />
          ) : mode === "batch" ? (
            <BatchForm pending={pending} onSubmit={submitBatch} />
          ) : (
            <FileForm policy={policy} pending={pending} onSubmit={submitFiles} />
          )}

          {(message || errorMessage) && (
            <div
              className={`mt-4 rounded-lg border px-4 py-3 text-sm ${
                errorMessage ? "border-red-200 bg-red-50 text-red-700" : "border-emerald-200 bg-emerald-50 text-emerald-700"
              }`}
              role="status"
            >
              {errorMessage ?? message}
            </div>
          )}
        </div>
      </section>

      <section className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
        <SourceTable sources={sources} />
        <aside className="space-y-5">
          <PolicyPanel policy={policy} />
          <FailurePanel failures={failures} />
        </aside>
      </section>
    </div>
  );
}

function UrlForm({ policy, pending, onSubmit }: { policy: SourcePolicyRead; pending: boolean; onSubmit: (event: FormEvent<HTMLFormElement>) => void }) {
  return (
    <form className="grid gap-4 lg:grid-cols-2" onSubmit={onSubmit}>
      <Field label="来源类型">
        <Select name="source_type" defaultValue="url" disabled={pending}>
          <option value="url">指定 URL</option>
          <option value="whitelist">白名单来源</option>
          <option value="official_api">官方 API</option>
          <option value="authorized_database">授权数据库</option>
        </Select>
      </Field>
      <Field label="白名单">
        <Select name="policy_key" defaultValue="" disabled={pending}>
          <option value="">自动匹配</option>
          {policy.whitelist_sources.map((item) => (
            <option key={item.key} value={item.key}>
              {item.name}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="URL" wide>
        <Input name="source_url" type="url" placeholder="https://www.stats.gov.cn/..." required disabled={pending} />
      </Field>
      <Field label="来源名称">
        <Input name="source_name" placeholder="例：国家统计局年度数据" disabled={pending} />
      </Field>
      <Field label="发布机构">
        <Input name="publisher" placeholder="例：国家统计局" disabled={pending} />
      </Field>
      <Field label="发布日期">
        <Input name="published_at" type="date" disabled={pending} />
      </Field>
      <Field label="授权状态">
        <Select name="license_status" defaultValue="public" disabled={pending}>
          {urlLicenseOptions.map((status) => (
            <option key={status} value={status}>
              {licenseStatusLabel(status)}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="来源层级">
        <Select name="tier" defaultValue="" disabled={pending}>
          <option value="">自动判断</option>
          {tierOptions.map((tier) => (
            <option key={tier} value={tier}>
              {sourceTierLabel(tier)}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="备注" wide>
        <Textarea name="description" rows={3} placeholder="例：用于验证市场规模和政策口径" disabled={pending} />
      </Field>
      <div className="lg:col-span-2">
        <SubmitButton pending={pending} label="接入 URL" icon={<Globe2 className="size-4" />} />
      </div>
    </form>
  );
}

function BatchForm({ pending, onSubmit }: { pending: boolean; onSubmit: (event: FormEvent<HTMLFormElement>) => void }) {
  return (
    <form className="grid gap-4" onSubmit={onSubmit}>
      <div className="grid gap-4 lg:grid-cols-3">
        <Field label="来源类型">
          <Select name="source_type" defaultValue="url" disabled={pending}>
            <option value="url">指定 URL</option>
            <option value="whitelist">白名单来源</option>
          </Select>
        </Field>
        <Field label="授权状态">
          <Select name="license_status" defaultValue="public" disabled={pending}>
            {urlLicenseOptions.map((status) => (
              <option key={status} value={status}>
                {licenseStatusLabel(status)}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="来源层级">
          <Select name="tier" defaultValue="" disabled={pending}>
            <option value="">自动判断</option>
            {tierOptions.map((tier) => (
              <option key={tier} value={tier}>
                {sourceTierLabel(tier)}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <Field label="URL 列表">
        <Textarea name="batch_urls" rows={8} placeholder={"https://example.com/report-1\nhttps://example.com/report-2"} required disabled={pending} />
      </Field>
      <SubmitButton pending={pending} label="批量接入" icon={<Layers3 className="size-4" />} />
    </form>
  );
}

function FileForm({ policy, pending, onSubmit }: { policy: SourcePolicyRead; pending: boolean; onSubmit: (event: FormEvent<HTMLFormElement>) => void }) {
  const accept = policy.supported_file_types.map((extension) => `.${extension}`).join(",");
  return (
    <form className="grid gap-4 lg:grid-cols-2" onSubmit={onSubmit}>
      <Field label="文件" wide>
        <Input name="files" type="file" accept={accept} multiple required disabled={pending} />
      </Field>
      <Field label="来源名称">
        <Input name="file_source_name" placeholder="默认使用文件名" disabled={pending} />
      </Field>
      <Field label="发布机构">
        <Input name="file_publisher" placeholder="例：用户内部资料库" disabled={pending} />
      </Field>
      <Field label="发布日期">
        <Input name="file_published_at" type="date" disabled={pending} />
      </Field>
      <Field label="授权状态">
        <Select name="file_license_status" defaultValue="user_uploaded" disabled={pending}>
          {fileLicenseOptions.map((status) => (
            <option key={status} value={status}>
              {licenseStatusLabel(status)}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="来源层级">
        <Select name="file_tier" defaultValue="tier_2" disabled={pending}>
          {tierOptions.map((tier) => (
            <option key={tier} value={tier}>
              {sourceTierLabel(tier)}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="备注" wide>
        <Textarea name="file_description" rows={3} placeholder="例：用户上传的行业白皮书、调研纪要或数据表" disabled={pending} />
      </Field>
      <label className="flex items-center gap-2 text-sm text-slate-700 lg:col-span-2">
        <input name="authorization_confirmed" type="checkbox" className="size-4 rounded border-slate-300 text-indigo-600" disabled={pending} />
        已确认上传资料具备内部研究使用授权
      </label>
      <div className="lg:col-span-2">
        <SubmitButton pending={pending} label="上传并解析" icon={<FileUp className="size-4" />} />
      </div>
    </form>
  );
}

function SourceTable({ sources }: { sources: ResearchSource[] }) {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
        <h2 className="text-sm font-semibold text-slate-900">来源池</h2>
        <Badge className="bg-slate-100 text-slate-600">{sources.length} 条</Badge>
      </div>
      {sources.length === 0 ? (
        <div className="px-5 py-10 text-center text-sm text-slate-400">暂无来源</div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] border-collapse text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-400">
              <tr>
                <th className="px-5 py-3 font-semibold">来源</th>
                <th className="px-4 py-3 font-semibold">类型</th>
                <th className="px-4 py-3 font-semibold">状态</th>
                <th className="px-4 py-3 font-semibold">层级</th>
                <th className="px-4 py-3 font-semibold">授权</th>
                <th className="px-4 py-3 font-semibold">解析</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {sources.map((source) => (
                <tr key={source.source_id} className="align-top">
                  <td className="max-w-[320px] px-5 py-4">
                    <p className="font-medium text-slate-900">{source.source_name}</p>
                    {source.publisher && <p className="mt-1 text-xs text-slate-500">{source.publisher}</p>}
                    {source.source_url && (
                      <a className="mt-1 block truncate text-xs text-indigo-600 underline" href={source.source_url} target="_blank" rel="noreferrer">
                        {source.source_url}
                      </a>
                    )}
                    {source.failure_reason && <p className="mt-2 text-xs leading-5 text-red-600">{translateApiErrorMessage(source.failure_reason)}</p>}
                  </td>
                  <td className="px-4 py-4 text-slate-600">{sourceTypeLabel(source.source_type)}</td>
                  <td className="px-4 py-4">
                    <Badge className={sourceStatusBadgeClass(source.status)}>{sourceStatusLabel(source.status)}</Badge>
                    {source.duplicate_count > 0 && <p className="mt-2 text-xs text-blue-600">重复 {source.duplicate_count} 次</p>}
                  </td>
                  <td className="px-4 py-4 text-slate-600">{sourceTierLabel(source.tier)}</td>
                  <td className="px-4 py-4 text-slate-600">{licenseStatusLabel(source.license_status)}</td>
                  <td className="px-4 py-4 text-slate-600">
                    <p>{readMetadataString(source, "parser") || "-"}</p>
                    <p className="mt-1 text-xs text-slate-400">{formatTextLength(source)}</p>
                    {readWarnings(source).map((warning) => (
                      <p key={warning} className="mt-1 text-xs text-amber-600">
                        {warning}
                      </p>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function PolicyPanel({ policy }: { policy: SourcePolicyRead }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white px-5 py-4">
      <div className="mb-4 flex items-center gap-2">
        <ShieldCheck className="size-4 text-emerald-600" aria-hidden="true" />
        <h2 className="text-sm font-semibold text-slate-900">接入规则</h2>
      </div>
      <div className="space-y-4 text-sm text-slate-600">
        <InfoLine label="文件格式" value={policy.supported_file_types.map((item) => `.${item}`).join(" / ")} />
        <InfoLine label="单文件上限" value={`${policy.max_file_size_mb} MB`} />
        <InfoLine label="单任务上限" value={`${policy.max_task_upload_mb} MB`} />
        <InfoLine label="受限关键词" value={policy.blocked_url_keywords.slice(0, 6).join(" / ")} />
      </div>
      <div className="mt-5 space-y-2">
        <p className="text-xs font-semibold uppercase text-slate-400">白名单</p>
        {policy.whitelist_sources.slice(0, 6).map((item) => (
          <div key={item.key} className="flex items-center justify-between gap-3 text-xs">
            <span className="text-slate-600">{item.name}</span>
            <span className="font-mono text-slate-400">{sourceTierLabel(item.tier)}</span>
          </div>
        ))}
      </div>
    </section>
  );
}

function FailurePanel({ failures }: { failures: ResearchSource[] }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white px-5 py-4">
      <div className="mb-4 flex items-center gap-2">
        <AlertTriangle className="size-4 text-red-600" aria-hidden="true" />
        <h2 className="text-sm font-semibold text-slate-900">失败来源</h2>
      </div>
      {failures.length === 0 ? (
        <p className="text-sm text-slate-400">暂无失败记录</p>
      ) : (
        <div className="space-y-3">
          {failures.map((source) => (
            <div key={source.source_id} className="border-b border-slate-100 pb-3 last:border-0 last:pb-0">
              <p className="text-sm font-medium text-slate-800">{source.source_name}</p>
              <p className="mt-1 text-xs leading-5 text-red-600">{translateApiErrorMessage(source.failure_reason)}</p>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function Stat({ label, value, tone = "slate" }: { label: string; value: number; tone?: "slate" | "emerald" | "red" | "blue" }) {
  const colorClass = {
    slate: "text-slate-900",
    emerald: "text-emerald-700",
    red: "text-red-700",
    blue: "text-blue-700"
  }[tone];

  return (
    <div className="rounded-xl border border-slate-200 bg-white px-5 py-4">
      <p className="text-xs font-semibold uppercase text-slate-400">{label}</p>
      <p className={`mt-2 text-2xl font-semibold ${colorClass}`}>{value}</p>
    </div>
  );
}

function Field({ label, children, wide = false }: { label: string; children: ReactNode; wide?: boolean }) {
  return (
    <label className={`block space-y-2 ${wide ? "lg:col-span-2" : ""}`}>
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

function ModeButton({
  active,
  disabled,
  onClick,
  icon,
  children
}: {
  active: boolean;
  disabled: boolean;
  onClick: () => void;
  icon: ReactNode;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      className={`inline-flex h-9 items-center justify-center gap-2 px-3 text-sm font-medium transition-colors ${
        active ? "rounded bg-white text-slate-950 shadow-sm" : "text-slate-500 hover:text-slate-900"
      }`}
      disabled={disabled}
      onClick={onClick}
    >
      {icon}
      {children}
    </button>
  );
}

function SubmitButton({ pending, label, icon }: { pending: boolean; label: string; icon: ReactNode }) {
  return (
    <Button type="submit" className="gap-2 bg-indigo-600 hover:bg-indigo-700" disabled={pending}>
      {pending ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : icon}
      {label}
    </Button>
  );
}

function InfoLine({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs text-slate-400">{label}</p>
      <p className="mt-1 break-words text-sm leading-6 text-slate-700">{value}</p>
    </div>
  );
}

function buildUrlPayload(formData: FormData, policy?: SourcePolicyRead): SourceUrlCreateInput {
  const sourceType = readString(formData, "source_type") as Exclude<SourceType, "file">;
  const tier = readString(formData, "tier") as SourceTier | "";
  const selectedPolicy = policy?.whitelist_sources.find((item) => item.key === readString(formData, "policy_key"));
  return {
    source_url: readString(formData, "source_url"),
    source_type: sourceType,
    source_name: readString(formData, "source_name") || selectedPolicy?.name || null,
    publisher: readString(formData, "publisher") || selectedPolicy?.publisher || null,
    published_at: toIsoDateTime(readString(formData, "published_at")),
    license_status: (readString(formData, "license_status") || selectedPolicy?.license_status || "public") as LicenseStatus,
    tier: tier || selectedPolicy?.tier || null,
    description: readString(formData, "description") || null,
    created_by: "local-user"
  };
}

function readString(formData: FormData, key: string): string {
  const value = formData.get(key);
  return typeof value === "string" ? value.trim() : "";
}

function toIsoDateTime(value: string): string | null {
  if (!value) {
    return null;
  }
  const parsed = new Date(`${value}T00:00:00`);
  return Number.isNaN(parsed.getTime()) ? null : parsed.toISOString();
}

function appendOptional(formData: FormData, key: string, value: string | null) {
  if (value) {
    formData.append(key, value);
  }
}

function summarizeSources(sources: ResearchSource[]) {
  return sources.reduce(
    (accumulator, source) => {
      accumulator.total += 1;
      if (source.status === "ready") {
        accumulator.ready += 1;
      }
      if (source.status === "blocked" || source.status === "failed") {
        accumulator.failed += 1;
      }
      accumulator.duplicates += source.duplicate_count;
      return accumulator;
    },
    { total: 0, ready: 0, failed: 0, duplicates: 0 }
  );
}

function mergeSources(current: ResearchSource[], incoming: ResearchSource[]): ResearchSource[] {
  const sourceMap = new Map(current.map((source) => [source.source_id, source]));
  for (const source of incoming) {
    sourceMap.set(source.source_id, source);
  }
  return Array.from(sourceMap.values()).sort((left, right) => Date.parse(right.created_at) - Date.parse(left.created_at));
}

function readMetadataString(source: ResearchSource, key: string): string | null {
  const value = source.metadata[key];
  return typeof value === "string" ? value : null;
}

function readWarnings(source: ResearchSource): string[] {
  const warnings = source.metadata.parse_warnings;
  return Array.isArray(warnings) ? warnings.filter((value): value is string => typeof value === "string") : [];
}

function formatTextLength(source: ResearchSource): string {
  const value = source.metadata.text_length;
  return typeof value === "number" ? `${value.toLocaleString("zh-CN")} 字符` : "-";
}
