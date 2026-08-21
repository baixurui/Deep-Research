import type { TaskStatus } from "./types";

const taskStatusLabels: Record<TaskStatus, string> = {
  created: "已创建",
  planning: "规划中",
  waiting_confirmation: "等待确认",
  ready_for_ingestion: "可进入资料接入"
};

export function taskStatusLabel(status: TaskStatus): string {
  return taskStatusLabels[status];
}
