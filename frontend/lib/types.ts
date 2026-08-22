export type TaskStatus =
  | "created"
  | "planning"
  | "waiting_confirmation"
  | "ready_for_ingestion"
  | "workspace_init_failed"
  | "needs_human_clarification"
  | "blocked_by_missing_input"
  | "cancelled";

export type PlanStatus =
  | "draft"
  | "waiting_confirmation"
  | "confirmed"
  | "modified"
  | "terminated"
  | "needs_human_clarification"
  | "blocked_by_missing_input";

export type ConfirmationAction = "confirm" | "modify" | "terminate";

export type WorkspaceInitStatus = "pending" | "initializing" | "ready" | "failed";

export type WorkspacePoolStatus = "empty" | "ready" | "active" | "blocked";

export interface ResearchTaskCreateInput {
  industry_name: string;
  region: string;
  time_range: string;
  research_goal: string;
  target_audience: string;
  exclusion_scope: string;
  created_by: string;
}

export interface ResearchTask extends ResearchTaskCreateInput {
  task_id: string;
  workspace_id: string | null;
  status: TaskStatus;
}

export interface SharedWorkspace {
  workspace_id: string;
  task_id: string;
  pool_statuses: Record<string, string>;
  source_pool_status: WorkspacePoolStatus;
  evidence_pool_status: WorkspacePoolStatus;
  draft_pool_status: WorkspacePoolStatus;
  chart_pool_status: WorkspacePoolStatus;
  review_record_status: WorkspacePoolStatus;
  init_status: WorkspaceInitStatus;
  failure_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface ResearchPlan {
  task_id: string;
  plan_id: string;
  hypotheses: unknown[];
  outline: Record<string, unknown>;
  agent_split: Record<string, unknown>;
  stage_plan: unknown[];
  handoff_to: string | null;
  status: PlanStatus;
  created_at: string | null;
  updated_at: string | null;
}

export interface QueuedPlanJob {
  job_id: string;
  status: "queued";
}

export interface PlanConfirmation {
  confirmation_id: string;
  task_id: string;
  plan_id: string;
  action: ConfirmationAction;
  comment: string | null;
  confirmed_by: string;
  next_status: TaskStatus | null;
  confirmed_at: string | null;
}

export interface ResearchTaskSummary {
  id: string;
  title: string;
  status: TaskStatus;
}

export interface ResearchPlanSummary {
  id: string;
  title: string;
}
