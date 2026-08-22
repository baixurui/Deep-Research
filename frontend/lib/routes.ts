export function buildTaskPath(taskId: string): string {
  return `/research-tasks/${encodeURIComponent(taskId)}`;
}

export function buildTaskIngestionPath(taskId: string): string {
  return `${buildTaskPath(taskId)}/ingestion`;
}

export function buildPlanConfirmationPath(planId: string): string {
  return `/research-plans/${encodeURIComponent(planId)}/confirm`;
}
