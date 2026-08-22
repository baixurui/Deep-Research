import { taskStatusBadgeClass, taskStatusDescription, taskStatusLabel } from "../lib/status";
import type { TaskStatus } from "../lib/types";
import { Badge } from "./ui/badge";

type TaskStatusCardProps = {
  status: TaskStatus;
  createdAt?: string | null;
  updatedAt?: string | null;
};

export function TaskStatusCard({ status, createdAt, updatedAt }: TaskStatusCardProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white px-6 py-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-slate-400">当前状态</p>
          <p className="mt-2 text-sm font-medium text-slate-600">{taskStatusDescription(status)}</p>
        </div>
        <Badge className={taskStatusBadgeClass(status)}>{taskStatusLabel(status)}</Badge>
      </div>
      {(createdAt || updatedAt) && (
        <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-400">
          {createdAt && <span>创建于 {formatDateTime(createdAt)}</span>}
          {updatedAt && <span>更新于 {formatDateTime(updatedAt)}</span>}
        </div>
      )}
    </section>
  );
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
