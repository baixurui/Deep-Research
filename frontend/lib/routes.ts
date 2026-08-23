export function buildTaskPath(taskId: string): string {
  return `/research-tasks/${encodeURIComponent(taskId)}`;
}

export function buildTaskIngestionPath(taskId: string): string {
  return `${buildTaskPath(taskId)}/ingestion`;
}

export function buildTaskDraftPath(taskId: string): string {
  return `${buildTaskPath(taskId)}/draft`;
}

export function buildTaskKnowledgeGraphPath(taskId: string): string {
  return `${buildTaskPath(taskId)}/knowledge-graph`;
}

export function buildPlanConfirmationPath(planId: string): string {
  return `/research-plans/${encodeURIComponent(planId)}/confirm`;
}
