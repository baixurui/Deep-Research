import {
  workspaceInitStatusLabel,
  workspacePoolStatusBadgeClass,
  workspacePoolStatusLabel
} from "../lib/status";
import type { SharedWorkspace, WorkspacePoolStatus } from "../lib/types";
import { Badge } from "./ui/badge";

type WorkspacePool = {
  key: keyof Pick<
    SharedWorkspace,
    | "source_pool_status"
    | "evidence_pool_status"
    | "draft_pool_status"
    | "chart_pool_status"
      | "review_record_status"
  >;
  summaryKey: "source" | "evidence" | "draft" | "chart" | "review";
  name: string;
  description: string;
};

type SharedWorkspaceSummaryProps = {
  workspaceId: string;
  workspace?: SharedWorkspace | null;
};

const pools: WorkspacePool[] = [
  { key: "source_pool_status", summaryKey: "source", name: "来源池", description: "原始资料来源登记" },
  { key: "evidence_pool_status", summaryKey: "evidence", name: "证据池", description: "结构化证据存储" },
  { key: "draft_pool_status", summaryKey: "draft", name: "草稿池", description: "报告草稿暂存区" },
  { key: "chart_pool_status", summaryKey: "chart", name: "图表池", description: "图表与可视化资产" },
  { key: "review_record_status", summaryKey: "review", name: "审核记录池", description: "人工审核日志" }
];

const workspacePoolStatuses: WorkspacePoolStatus[] = ["empty", "ready", "active", "blocked"];

export function SharedWorkspaceSummary({ workspaceId, workspace }: SharedWorkspaceSummaryProps) {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-5 py-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-wider text-slate-400">Shared Workspace</p>
          <p className="mt-1 text-sm font-semibold text-slate-800">{workspaceId}</p>
        </div>
        {workspace && <Badge className="bg-indigo-50 text-indigo-700">{workspaceInitStatusLabel(workspace.init_status)}</Badge>}
      </div>
      <div className="grid grid-cols-1 divide-y divide-slate-100 sm:grid-cols-2 sm:divide-x sm:divide-y-0">
        {pools.map((pool, index) => {
          const status = getPoolStatus(workspace, pool);
          const summaryStatus = getPoolSummaryStatus(workspace, pool);
          return (
            <div
              key={pool.key}
              className={`px-5 py-4 ${index < 2 ? "sm:border-b sm:border-slate-100" : ""} ${
                index === 4 ? "sm:col-span-2 sm:border-t sm:border-slate-100" : ""
              }`}
            >
              <div className="flex items-center gap-2">
                <p className="text-sm font-medium text-slate-800">{pool.name}</p>
                <Badge className={workspacePoolStatusBadgeClass(status as WorkspacePoolStatus)}>
                  {workspacePoolStatusLabel(status as WorkspacePoolStatus)}
                </Badge>
              </div>
              <p className="mt-1 text-xs text-slate-400">{pool.description}</p>
              <p className="mt-2 text-xs text-slate-500">汇总状态：{workspacePoolStatusLabel(summaryStatus)}</p>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function getPoolStatus(workspace: SharedWorkspace | null | undefined, pool: WorkspacePool): WorkspacePoolStatus {
  return workspace?.[pool.key] ?? "empty";
}

function getPoolSummaryStatus(workspace: SharedWorkspace | null | undefined, pool: WorkspacePool): WorkspacePoolStatus {
  if (!workspace) {
    return "empty";
  }

  const rawValue = workspace.pool_statuses[pool.summaryKey];
  if (isWorkspacePoolStatus(rawValue)) {
    return rawValue;
  }

  return getPoolStatus(workspace, pool);
}

function isWorkspacePoolStatus(value: unknown): value is WorkspacePoolStatus {
  return typeof value === "string" && workspacePoolStatuses.includes(value as WorkspacePoolStatus);
}
