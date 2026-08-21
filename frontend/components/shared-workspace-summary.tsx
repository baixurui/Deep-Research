import { Badge } from "./ui/badge";

type WorkspacePool = {
  name: string;
  status: "已就绪" | "初始化中" | "未初始化";
  description: string;
  count: number;
};

type SharedWorkspaceSummaryProps = {
  workspaceId: string;
  initStatus?: "已就绪" | "初始化中" | "未初始化";
};

const pools: WorkspacePool[] = [
  { name: "来源池", status: "已就绪", description: "原始资料来源登记", count: 0 },
  { name: "证据池", status: "已就绪", description: "结构化证据存储", count: 0 },
  { name: "草稿池", status: "已就绪", description: "报告草稿暂存区", count: 0 },
  { name: "图表池", status: "未初始化", description: "图表与可视化资产", count: 0 },
  { name: "审核记录池", status: "已就绪", description: "人工审核日志", count: 0 }
];

const poolBadgeClasses: Record<WorkspacePool["status"], string> = {
  已就绪: "bg-emerald-50 text-emerald-700",
  初始化中: "bg-indigo-50 text-indigo-700",
  未初始化: "bg-slate-100 text-slate-500"
};

export function SharedWorkspaceSummary({ workspaceId, initStatus = "已就绪" }: SharedWorkspaceSummaryProps) {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-5 py-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-wider text-slate-400">Shared Workspace</p>
          <p className="mt-1 text-sm font-semibold text-slate-800">{workspaceId}</p>
        </div>
        <Badge className={poolBadgeClasses[initStatus]}>{initStatus}</Badge>
      </div>
      <div className="grid grid-cols-1 divide-y divide-slate-100 sm:grid-cols-2 sm:divide-x sm:divide-y-0">
        {pools.map((pool, index) => (
          <div
            key={pool.name}
            className={`px-5 py-4 ${index < 2 ? "sm:border-b sm:border-slate-100" : ""} ${
              index === 4 ? "sm:col-span-2 sm:border-t sm:border-slate-100" : ""
            }`}
          >
            <div className="flex items-center gap-2">
              <p className="text-sm font-medium text-slate-800">{pool.name}</p>
              <Badge className={poolBadgeClasses[pool.status]}>{pool.status}</Badge>
            </div>
            <p className="mt-1 text-xs text-slate-400">{pool.description}</p>
            <p className="mt-2 text-xs font-mono text-slate-500">{pool.count} 条记录</p>
          </div>
        ))}
      </div>
    </section>
  );
}
