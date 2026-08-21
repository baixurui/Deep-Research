export type TaskStatus = "created" | "planning" | "waiting_confirmation" | "ready_for_ingestion";

export interface ResearchTaskSummary {
  id: string;
  title: string;
  status: TaskStatus;
}

export interface ResearchPlanSummary {
  id: string;
  title: string;
}
