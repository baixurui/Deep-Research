import { Badge } from "./ui/badge";

export type MainTaskStatus = "已创建" | "规划中" | "等待确认" | "可进入资料接入";

type TaskStatusCardProps = {
  status: MainTaskStatus;
  createdAt?: string;
  updatedAt?: string;
};

const statusClasses: Record<MainTaskStatus, string> = {
  已创建: "bg-slate-100 text-slate-600",
  规划中: "bg-indigo-50 text-indigo-700",
  等待确认: "bg-amber-50 text-amber-700",
  可进入资料接入: "bg-emerald-50 text-emerald-700"
};

const nextActions: Record<MainTaskStatus, string> = {
  已创建: "等待 Shared Workspace 初始化",
  规划中: "ChiefArchitect 正在生成研究计划",
  等待确认: "研究计划已就绪，请前往确认后方可继续",
  可进入资料接入: "计划已确认，可进入资料接入阶段"
};

export function TaskStatusCard({ status, createdAt, updatedAt }: TaskStatusCardProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white px-6 py-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-slate-400">当前状态</p>
          <p className="mt-2 text-sm font-medium text-slate-600">{nextActions[status]}</p>
        </div>
        <Badge className={statusClasses[status]}>{status}</Badge>
      </div>
      {(createdAt || updatedAt) && (
        <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-400">
          {createdAt && <span>创建于 {createdAt}</span>}
          {updatedAt && <span>更新于 {updatedAt}</span>}
        </div>
      )}
    </section>
  );
}
