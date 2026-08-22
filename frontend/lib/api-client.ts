import type {
  ConfirmationAction,
  PlanConfirmation,
  QueuedPlanJob,
  ResearchPlan,
  ResearchTask,
  ResearchTaskCreateInput,
  SharedWorkspace
} from "./types";

const API_PREFIX = "/api/v1";

function encodePathSegment(value: string): string {
  return encodeURIComponent(value);
}

function buildApiUrl(path: string): string {
  if (typeof window !== "undefined") {
    return path;
  }

  const apiBaseUrl = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";
  return `${apiBaseUrl}${path}`;
}

async function requestJson<TResponse>(path: string, init?: RequestInit): Promise<TResponse> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", "application/json");

  if (init?.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(buildApiUrl(path), {
    ...init,
    headers,
    cache: init?.cache ?? "no-store"
  });

  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response), response.status);
  }

  return (await response.json()) as TResponse;
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") {
      return body.detail;
    }
    if (Array.isArray(body.detail)) {
      return body.detail.map((item) => JSON.stringify(item)).join("；");
    }
  } catch {
    // Fall through to the generic status message.
  }

  return `请求失败（${response.status}）`;
}

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

export function buildTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}`;
}

export function buildPlanUrl(planId: string): string {
  return `${API_PREFIX}/research-plans/${encodePathSegment(planId)}`;
}

export function buildLatestPlanForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/plans/latest`;
}

export function createResearchTask(payload: ResearchTaskCreateInput): Promise<ResearchTask> {
  return requestJson<ResearchTask>(`${API_PREFIX}/research-tasks`, {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function getResearchTask(taskId: string): Promise<ResearchTask> {
  return requestJson<ResearchTask>(buildTaskUrl(taskId));
}

export function getSharedWorkspace(workspaceId: string): Promise<SharedWorkspace> {
  return requestJson<SharedWorkspace>(`${API_PREFIX}/shared-workspaces/${encodePathSegment(workspaceId)}`);
}

export function generateResearchPlan(taskId: string): Promise<ResearchPlan | QueuedPlanJob> {
  return requestJson<ResearchPlan | QueuedPlanJob>(`${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/plans`, {
    method: "POST"
  });
}

export function getResearchPlan(planId: string): Promise<ResearchPlan> {
  return requestJson<ResearchPlan>(buildPlanUrl(planId));
}

export function getLatestPlanForTask(taskId: string): Promise<ResearchPlan> {
  return requestJson<ResearchPlan>(buildLatestPlanForTaskUrl(taskId));
}

export function confirmResearchPlan(
  planId: string,
  payload: { action: ConfirmationAction; comment?: string | null; confirmed_by: string }
): Promise<PlanConfirmation> {
  return requestJson<PlanConfirmation>(`${API_PREFIX}/research-plans/${encodePathSegment(planId)}/confirmations`, {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function terminateResearchTask(taskId: string, reason: string): Promise<{ task_id: string; status: string; message: string }> {
  return requestJson(`${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/terminate`, {
    method: "POST",
    body: JSON.stringify({ reason })
  });
}

export function isGeneratedResearchPlan(response: ResearchPlan | QueuedPlanJob): response is ResearchPlan {
  return "plan_id" in response;
}
