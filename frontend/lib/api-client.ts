const API_PREFIX = "/api/v1";

function encodePathSegment(value: string): string {
  return encodeURIComponent(value);
}

export function buildTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}`;
}

export function buildPlanUrl(planId: string): string {
  return `${API_PREFIX}/research-plans/${encodePathSegment(planId)}`;
}
