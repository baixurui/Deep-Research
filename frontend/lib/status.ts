import type { PlanStatus, TaskStatus, WorkspaceInitStatus, WorkspacePoolStatus } from "./types";

const taskStatusLabels: Record<TaskStatus, string> = {
  created: "已创建",
  planning: "规划中",
  waiting_confirmation: "等待确认",
  ready_for_ingestion: "可进入资料接入",
  workspace_init_failed: "工作区初始化失败",
  needs_human_clarification: "需要人工澄清",
  blocked_by_missing_input: "缺少输入",
  cancelled: "已取消"
};

const taskStatusDescriptions: Record<TaskStatus, string> = {
  created: "等待 Shared Workspace 初始化。",
  planning: "ChiefArchitect 正在生成研究计划。",
  waiting_confirmation: "研究计划已生成，请确认后进入下一阶段。",
  ready_for_ingestion: "计划已确认，可进入资料接入阶段。",
  workspace_init_failed: "工作区初始化失败，需要检查后端日志。",
  needs_human_clarification: "系统需要更多输入才能继续。",
  blocked_by_missing_input: "缺少必要资料，流程暂时阻塞。",
  cancelled: "任务已终止。"
};

const taskStatusBadgeClasses: Record<TaskStatus, string> = {
  created: "bg-slate-100 text-slate-600",
  planning: "bg-indigo-50 text-indigo-700",
  waiting_confirmation: "bg-amber-50 text-amber-700",
  ready_for_ingestion: "bg-emerald-50 text-emerald-700",
  workspace_init_failed: "bg-red-50 text-red-700",
  needs_human_clarification: "bg-blue-50 text-blue-700",
  blocked_by_missing_input: "bg-orange-50 text-orange-700",
  cancelled: "bg-slate-100 text-slate-500"
};

const planStatusLabels: Record<PlanStatus, string> = {
  draft: "草稿",
  waiting_confirmation: "等待确认",
  confirmed: "已确认",
  modified: "已提交修改",
  terminated: "已终止",
  needs_human_clarification: "需要人工澄清",
  blocked_by_missing_input: "缺少输入"
};

const planStatusBadgeClasses: Record<PlanStatus, string> = {
  draft: "bg-slate-100 text-slate-600",
  waiting_confirmation: "bg-amber-50 text-amber-700",
  confirmed: "bg-emerald-50 text-emerald-700",
  modified: "bg-blue-50 text-blue-700",
  terminated: "bg-slate-100 text-slate-500",
  needs_human_clarification: "bg-blue-50 text-blue-700",
  blocked_by_missing_input: "bg-orange-50 text-orange-700"
};

const workspaceInitStatusLabels: Record<WorkspaceInitStatus, string> = {
  pending: "待初始化",
  initializing: "初始化中",
  ready: "已就绪",
  failed: "初始化失败"
};

const workspacePoolStatusLabels: Record<WorkspacePoolStatus, string> = {
  empty: "空",
  ready: "已就绪",
  active: "使用中",
  blocked: "阻塞"
};

const workspacePoolBadgeClasses: Record<WorkspacePoolStatus, string> = {
  empty: "bg-slate-100 text-slate-500",
  ready: "bg-emerald-50 text-emerald-700",
  active: "bg-indigo-50 text-indigo-700",
  blocked: "bg-red-50 text-red-700"
};

export function taskStatusLabel(status: TaskStatus): string {
  return taskStatusLabels[status];
}

export function taskStatusDescription(status: TaskStatus): string {
  return taskStatusDescriptions[status];
}

export function taskStatusBadgeClass(status: TaskStatus): string {
  return taskStatusBadgeClasses[status];
}

export function planStatusLabel(status: PlanStatus): string {
  return planStatusLabels[status];
}

export function planStatusBadgeClass(status: PlanStatus): string {
  return planStatusBadgeClasses[status];
}

export function isPlanWaitingConfirmation(status: PlanStatus): boolean {
  return status === "waiting_confirmation";
}

export function workspaceInitStatusLabel(status: WorkspaceInitStatus): string {
  return workspaceInitStatusLabels[status];
}

export function workspacePoolStatusLabel(status: WorkspacePoolStatus): string {
  return workspacePoolStatusLabels[status];
}

export function workspacePoolStatusBadgeClass(status: WorkspacePoolStatus): string {
  return workspacePoolBadgeClasses[status];
}
