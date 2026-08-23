import type {
  AgentRun,
  CitationTrace,
  CitationTraceGenerateRequest,
  CitationTraceGenerationResult,
  DraftChartUpdateRequest,
  DraftChartUpdateResult,
  ConfirmationAction,
  EvidenceExtractRequest,
  EvidenceExtractionResult,
  EvidenceMap,
  ReportExport,
  ReportExportCreateRequest,
  ReportExportCreateResult,
  HumanReviewApplyRequest,
  HumanReviewApplyResult,
  HumanReviewRevision,
  KnowledgeGraphRead,
  KnowledgeGraphRebuildRequest,
  KnowledgeGraphRebuildResult,
  PlanConfirmation,
  QueuedPlanJob,
  QualityReview,
  QualityReviewRunRequest,
  QualityReviewRunResult,
  ReportChartRecipe,
  ResearchEvidence,
  ResearchPlan,
  ResearchReportDraft,
  ResearchSource,
  ResearchTask,
  ResearchTaskCreateInput,
  ResearchTaskDeleteResult,
  ResearchTaskSummary,
  ReportTemplate,
  ReportTemplateKey,
  ReportDraftGenerateRequest,
  ReportDraftGenerationResult,
  SharedWorkspace,
  SourceDiscoveryCandidate,
  SourceDiscoveryImportRequest,
  SourceDiscoveryImportResult,
  SourceDiscoveryRequest,
  SourceDiscoveryResult,
  SourceDiscoveryRun,
  SourceDiscoverySuggestion,
  SourceBatchResult,
  SourceIngestionResult,
  SourcePolicyRead,
  SourceUrlCreateInput
} from "./types";

const API_PREFIX = "/api/v1";

function encodePathSegment(value: string): string {
  return encodeURIComponent(value);
}

function buildApiUrl(path: string): string {
  if (typeof window !== "undefined") {
    const publicApiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL;
    return publicApiBaseUrl ? `${publicApiBaseUrl}${path}` : path;
  }

  const apiBaseUrl = process.env.API_BASE_URL ?? "http://127.0.0.1:8000";
  return `${apiBaseUrl}${path}`;
}

async function requestJson<TResponse>(path: string, init?: RequestInit): Promise<TResponse> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", "application/json");

  if (init?.body && !isFormDataBody(init.body) && !headers.has("Content-Type")) {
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
    if (body.detail !== undefined) {
      return translateApiErrorMessage(body.detail, response.status);
    }
  } catch {
    // Fall through to the generic status message.
  }

  return `请求失败（${response.status}）`;
}

const backendErrorTranslations: Record<string, string> = {
  "Source discovery failed": "资料发现失败，请稍后重试。",
  "Bocha search request failed": "博查搜索请求失败，请稍后重试。",
  "BOCHA_API_KEY is required": "缺少博查 API Key，请检查后端环境变量。",
  "Research task not found": "未找到研究任务。",
  "Research plan not found": "未找到研究计划。",
  "Evidence extraction failed": "证据抽取失败，请稍后重试。",
  "Report draft generation failed": "报告初稿生成失败，请稍后重试。",
  "Citation trace generation failed": "引用溯源生成失败，请稍后重试。",
  "Quality review failed": "质量门禁运行失败，请稍后重试。",
  "Quality review generation failed": "质量门禁运行失败，请稍后重试。",
  "Human review failed": "人审修订失败，请稍后重试。",
  "Human review generation failed": "人审修订失败，请稍后重试。",
  "Report export failed": "版本导出失败，请稍后重试。",
  "Report export generation failed": "版本导出失败，请稍后重试。",
  "Report export not found": "未找到版本导出记录。",
  "Shared workspace not found": "未找到共享工作区。",
  "Shared Workspace is not initialized": "共享工作区尚未初始化，请返回任务详情检查工作区状态。",
  "Shared Workspace is not ready": "共享工作区尚未就绪，请稍后重试或返回任务详情检查工作区状态。",
  "Shared workspace is not initialized": "共享工作区尚未初始化，请返回任务详情检查工作区状态。",
  "Shared workspace is not ready": "共享工作区尚未就绪，请稍后重试或返回任务详情检查工作区状态。",
  "BAILIAN_API_KEY is required": "缺少百炼 API Key，请检查后端环境变量。",
  "BAILIAN_BASE_URL is required": "缺少百炼服务地址，请检查后端环境变量。",
  "Bailian request failed": "百炼模型请求失败，请稍后重试。",
  "Bailian response content must be valid JSON": "百炼模型返回内容不是有效 JSON，请稍后重试。",
  "Bailian response JSON must be an object": "百炼模型返回 JSON 格式不符合要求，请稍后重试。",
  "Failed to fetch": "网络请求失败，请检查后端服务是否可用。",
  "NetworkError when attempting to fetch resource.": "网络请求失败，请检查后端服务是否可用。",
  "Load failed": "网络请求失败，请检查后端服务是否可用。",
  "Internal Server Error": "服务器内部错误，请稍后重试。",
  "Not Found": "未找到请求的资源。",
  "Method Not Allowed": "请求方法不被允许。",
  Unauthorized: "未授权，请重新登录或检查访问权限。",
  Forbidden: "没有权限执行该操作。"
};

const fieldLabels: Record<string, string> = {
  query: "搜索词",
  freshness: "时间范围",
  count: "候选数量",
  summary: "摘要",
  candidates: "候选来源",
  candidate_id: "候选来源",
  action: "操作",
  authorization_confirmed: "授权确认",
  batch_urls: "URL 列表",
  comment: "说明",
  confirmed_by: "确认人",
  created_by: "创建人",
  description: "备注",
  exclusion_scope: "排除范围",
  file: "文件",
  force: "重新抽取",
  industry_name: "研究行业",
  license_status: "授权状态",
  published_at: "发布日期",
  publisher: "发布机构",
  region: "研究地区",
  report_template: "报告模板",
  research_goal: "研究目的",
  source_name: "来源名称",
  source_ids: "来源范围",
  source_type: "来源类型",
  source_url: "URL",
  target_audience: "目标读者",
  tier: "来源层级",
  time_range: "时间范围",
  max_evidence_per_section: "每章证据上限",
  reviewer_id: "审阅人",
  revision_mode: "修订方式",
  section_id: "章节",
  instruction: "修订意见",
  quality_review_id: "质量门禁记录",
  replacement_summary: "替换摘要",
  replacement_claims: "替换 Claim",
  clear_missing_evidence_note: "清除待补证标记",
  export_format: "导出格式",
  require_quality_passed: "质量门禁",
  include_citations: "引用溯源",
  include_quality_review: "质量门禁快照",
  include_human_review: "人审修订快照",
  include_evidence: "证据快照",
  include_sources: "来源快照",
  title: "标题",
  chart_type: "图表类型",
  data_points: "图表数据点",
  interpretation: "图表解读",
  edit_note: "编辑说明",
  edited_by: "编辑人"
};

export function translateApiErrorMessage(detail: unknown, status?: number): string {
  if (typeof detail === "string") {
    return translateErrorString(detail, status);
  }

  if (Array.isArray(detail)) {
    const messages = detail.map((item) => translateValidationDetail(item, status)).filter(Boolean);
    return messages.length > 0 ? messages.join("；") : defaultErrorMessage(status);
  }

  if (isRecord(detail)) {
    const message = readStringField(detail, "msg") ?? readStringField(detail, "message") ?? readStringField(detail, "detail");
    return message ? translateErrorString(message, status) : defaultErrorMessage(status);
  }

  return defaultErrorMessage(status);
}

function translateValidationDetail(detail: unknown, status?: number): string {
  if (!isRecord(detail)) {
    return translateApiErrorMessage(detail, status);
  }

  const fieldName = getValidationFieldName(detail.loc);
  const rawMessage = readStringField(detail, "msg") ?? "";
  const type = readStringField(detail, "type") ?? undefined;
  const translatedMessage = translateValidationMessage(rawMessage, type, status);
  return fieldName ? `${fieldName}：${translatedMessage}` : translatedMessage;
}

function translateValidationMessage(message: string, type?: string, status?: number): string {
  const normalizedMessage = message.trim();
  if (type === "missing" || normalizedMessage.toLowerCase() === "field required") {
    return "必填项缺失";
  }
  if (normalizedMessage.startsWith("Value error, ")) {
    return translateErrorString(normalizedMessage.replace("Value error, ", ""), status);
  }
  if (normalizedMessage.includes("valid URL")) {
    return "请输入有效 URL";
  }
  if (normalizedMessage.includes("valid UUID")) {
    return "请输入有效 ID";
  }
  if (normalizedMessage.includes("at least 1 character")) {
    return "不能为空";
  }
  if (normalizedMessage.includes("at most")) {
    const length = normalizedMessage.match(/at most (\d+)/)?.[1];
    return length ? `长度不能超过 ${length} 个字符` : "长度超过限制";
  }
  if (normalizedMessage.includes("Input should be")) {
    return "取值不在允许范围内";
  }
  return translateErrorString(normalizedMessage, status);
}

function translateErrorString(message: string, status?: number): string {
  const trimmedMessage = stripErrorPrefix(message.trim());
  if (!trimmedMessage) {
    return defaultErrorMessage(status);
  }
  if (backendErrorTranslations[trimmedMessage]) {
    return backendErrorTranslations[trimmedMessage];
  }
  if (trimmedMessage.startsWith("Unknown agent_id")) {
    return "未知 Agent，请检查任务配置。";
  }
  if (trimmedMessage.startsWith("Failed to enqueue task")) {
    return "任务入队失败，请稍后重试。";
  }
  if (trimmedMessage.startsWith("来源请求失败：")) {
    return "来源请求失败，请检查 URL 是否可访问或稍后重试。";
  }
  if (containsChinese(trimmedMessage)) {
    return trimmedMessage;
  }
  return defaultErrorMessage(status);
}

function stripErrorPrefix(message: string): string {
  return message.replace(/^(ApiError|Error|TypeError):\s+/, "");
}

function getValidationFieldName(loc: unknown): string | null {
  if (!Array.isArray(loc)) {
    return null;
  }
  const field = loc.filter((item) => !["body", "query", "path", "form", "formData"].includes(String(item))).at(-1);
  if (field === undefined) {
    return null;
  }
  const fieldKey = String(field);
  return fieldLabels[fieldKey] ?? fieldKey;
}

function defaultErrorMessage(status?: number): string {
  if (status === 400) {
    return "请求参数不合法，请检查后重试。";
  }
  if (status === 401) {
    return "未授权，请重新登录或检查访问权限。";
  }
  if (status === 403) {
    return "没有权限执行该操作。";
  }
  if (status === 404) {
    return "未找到请求的资源。";
  }
  if (status === 409) {
    return "当前状态不允许执行该操作，请刷新页面后重试。";
  }
  if (status === 413) {
    return "上传内容超过大小限制。";
  }
  if (status === 415) {
    return "不支持的文件类型。";
  }
  if (status === 422) {
    return "提交内容校验失败，请检查表单。";
  }
  if (status && status >= 500) {
    return "服务器内部错误，请稍后重试。";
  }
  return status ? `请求失败（${status}）` : "请求失败，请稍后重试。";
}

function readStringField(record: Record<string, unknown>, key: string): string | null {
  const value = record[key];
  return typeof value === "string" ? value : null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function containsChinese(value: string): boolean {
  return /[\u4e00-\u9fff]/.test(value);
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

export function buildTasksUrl(): string {
  return `${API_PREFIX}/research-tasks`;
}

export function buildReportTemplatesUrl(): string {
  return `${API_PREFIX}/report-templates`;
}

export function buildReportChartRecipesUrl(reportTemplate?: ReportTemplateKey | null): string {
  return withQuery(`${API_PREFIX}/report-chart-recipes`, { report_template: reportTemplate });
}

export function buildPlanUrl(planId: string): string {
  return `${API_PREFIX}/research-plans/${encodePathSegment(planId)}`;
}

export function buildLatestPlanForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/plans/latest`;
}

export function buildAgentRunsForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/agent-runs`;
}

export function buildSourcesForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/sources`;
}

export function buildSourceDiscoveryRunsUrl(taskId: string): string {
  return `${buildSourcesForTaskUrl(taskId)}/discovery-runs`;
}

export function buildSourceDiscoveryCandidatesUrl(taskId: string): string {
  return `${buildSourcesForTaskUrl(taskId)}/discovery-candidates`;
}

export function buildSourceDiscoverySuggestionsUrl(taskId: string): string {
  return `${buildSourcesForTaskUrl(taskId)}/discovery-suggestions`;
}

export function buildSourceDiscoverUrl(taskId: string): string {
  return `${buildSourcesForTaskUrl(taskId)}/discover`;
}

export function buildImportDiscoveredSourcesUrl(taskId: string): string {
  return `${buildSourcesForTaskUrl(taskId)}/import-discovered`;
}

export function buildEvidenceForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/evidence`;
}

export function buildEvidenceForSourceUrl(taskId: string, sourceId: string): string {
  return `${buildSourcesForTaskUrl(taskId)}/${encodePathSegment(sourceId)}/evidence`;
}

export function buildEvidenceExtractUrl(taskId: string): string {
  return `${buildEvidenceForTaskUrl(taskId)}/extract`;
}

export function buildDraftsForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/drafts`;
}

export function buildLatestDraftForTaskUrl(taskId: string): string {
  return `${buildDraftsForTaskUrl(taskId)}/latest`;
}

export function buildDraftForTaskUrl(taskId: string, draftId: string): string {
  return `${buildDraftsForTaskUrl(taskId)}/${encodePathSegment(draftId)}`;
}

export function buildDraftChartUrl(taskId: string, draftId: string, chartId: string): string {
  return `${buildDraftForTaskUrl(taskId, draftId)}/charts/${encodePathSegment(chartId)}`;
}

export function buildDraftChartSvgUrl(taskId: string, draftId: string, chartId: string): string {
  return `${buildDraftChartUrl(taskId, draftId, chartId)}/svg`;
}

export function buildDraftChartDataUrl(taskId: string, draftId: string, chartId: string): string {
  return `${buildDraftChartUrl(taskId, draftId, chartId)}/data`;
}

export function buildDraftGenerateUrl(taskId: string): string {
  return `${buildDraftsForTaskUrl(taskId)}/generate`;
}

export function buildCitationsForDraftUrl(taskId: string, draftId: string): string {
  return `${buildDraftForTaskUrl(taskId, draftId)}/citations`;
}

export function buildCitationTraceUrl(taskId: string, draftId: string): string {
  return `${buildCitationsForDraftUrl(taskId, draftId)}/trace`;
}

export function buildLatestCitationsForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/citations/latest`;
}

export function buildLatestEvidenceMapForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/evidence-map/latest`;
}

export function buildEvidenceMapForDraftUrl(taskId: string, draftId: string): string {
  return `${buildDraftForTaskUrl(taskId, draftId)}/evidence-map`;
}

export function buildLatestKnowledgeGraphForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/knowledge-graph/latest`;
}

export function buildKnowledgeGraphForDraftUrl(taskId: string, draftId: string): string {
  return `${buildDraftForTaskUrl(taskId, draftId)}/knowledge-graph`;
}

export function buildRebuildKnowledgeGraphForDraftUrl(taskId: string, draftId: string): string {
  return `${buildKnowledgeGraphForDraftUrl(taskId, draftId)}/rebuild`;
}

export function buildQualityReviewsForDraftUrl(taskId: string, draftId: string): string {
  return `${buildDraftForTaskUrl(taskId, draftId)}/quality-reviews`;
}

export function buildQualityReviewRunUrl(taskId: string, draftId: string): string {
  return `${buildQualityReviewsForDraftUrl(taskId, draftId)}/run`;
}

export function buildLatestQualityReviewForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/quality-reviews/latest`;
}

export function buildHumanReviewsForDraftUrl(taskId: string, draftId: string): string {
  return `${buildDraftForTaskUrl(taskId, draftId)}/human-reviews`;
}

export function buildHumanReviewApplyUrl(taskId: string, draftId: string): string {
  return `${buildHumanReviewsForDraftUrl(taskId, draftId)}/apply`;
}

export function buildLatestHumanReviewForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/human-reviews/latest`;
}

export function buildExportsForDraftUrl(taskId: string, draftId: string): string {
  return `${buildDraftForTaskUrl(taskId, draftId)}/exports`;
}

export function buildLatestExportForTaskUrl(taskId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/exports/latest`;
}

export function buildExportDownloadUrl(taskId: string, exportId: string): string {
  return `${API_PREFIX}/research-tasks/${encodePathSegment(taskId)}/exports/${encodePathSegment(exportId)}/download`;
}

export function createResearchTask(payload: ResearchTaskCreateInput): Promise<ResearchTask> {
  return requestJson<ResearchTask>(buildTasksUrl(), {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function getResearchTasks(): Promise<ResearchTaskSummary[]> {
  return requestJson<ResearchTaskSummary[]>(buildTasksUrl());
}

export function getReportTemplates(): Promise<ReportTemplate[]> {
  return requestJson<ReportTemplate[]>(buildReportTemplatesUrl());
}

export function getReportChartRecipes(reportTemplate?: ReportTemplateKey | null): Promise<ReportChartRecipe[]> {
  return requestJson<ReportChartRecipe[]>(buildReportChartRecipesUrl(reportTemplate));
}

export function getResearchTask(taskId: string): Promise<ResearchTask> {
  return requestJson<ResearchTask>(buildTaskUrl(taskId));
}

export function deleteResearchTask(taskId: string): Promise<ResearchTaskDeleteResult> {
  return requestJson<ResearchTaskDeleteResult>(buildTaskUrl(taskId), {
    method: "DELETE"
  });
}

export function getSharedWorkspace(workspaceId: string): Promise<SharedWorkspace> {
  return requestJson<SharedWorkspace>(`${API_PREFIX}/shared-workspaces/${encodePathSegment(workspaceId)}`);
}

export function getSourcePolicy(): Promise<SourcePolicyRead> {
  return requestJson<SourcePolicyRead>(`${API_PREFIX}/source-policies`);
}

export function getAgentRunsForTask(taskId: string): Promise<AgentRun[]> {
  return requestJson<AgentRun[]>(buildAgentRunsForTaskUrl(taskId));
}

export function getSourcesForTask(taskId: string): Promise<ResearchSource[]> {
  return requestJson<ResearchSource[]>(buildSourcesForTaskUrl(taskId));
}

export function getSourceDiscoveryRuns(taskId: string): Promise<SourceDiscoveryRun[]> {
  return requestJson<SourceDiscoveryRun[]>(buildSourceDiscoveryRunsUrl(taskId));
}

export function getSourceDiscoveryCandidates(taskId: string): Promise<SourceDiscoveryCandidate[]> {
  return requestJson<SourceDiscoveryCandidate[]>(buildSourceDiscoveryCandidatesUrl(taskId));
}

export function getSourceDiscoverySuggestions(taskId: string): Promise<SourceDiscoverySuggestion> {
  return requestJson<SourceDiscoverySuggestion>(buildSourceDiscoverySuggestionsUrl(taskId));
}

export function getEvidenceForTask(
  taskId: string,
  filters?: { source_id?: string | null; status?: string | null; subject?: string | null }
): Promise<ResearchEvidence[]> {
  return requestJson<ResearchEvidence[]>(withQuery(buildEvidenceForTaskUrl(taskId), filters));
}

export function getEvidenceForSource(taskId: string, sourceId: string): Promise<ResearchEvidence[]> {
  return requestJson<ResearchEvidence[]>(buildEvidenceForSourceUrl(taskId, sourceId));
}

export function getDraftsForTask(taskId: string): Promise<ResearchReportDraft[]> {
  return requestJson<ResearchReportDraft[]>(buildDraftsForTaskUrl(taskId));
}

export function getLatestDraftForTask(taskId: string): Promise<ResearchReportDraft> {
  return requestJson<ResearchReportDraft>(buildLatestDraftForTaskUrl(taskId));
}

export function getDraftForTask(taskId: string, draftId: string): Promise<ResearchReportDraft> {
  return requestJson<ResearchReportDraft>(buildDraftForTaskUrl(taskId, draftId));
}

export function getCitationsForDraft(taskId: string, draftId: string): Promise<CitationTrace[]> {
  return requestJson<CitationTrace[]>(buildCitationsForDraftUrl(taskId, draftId));
}

export function getLatestCitationsForTask(taskId: string): Promise<CitationTraceGenerationResult> {
  return requestJson<CitationTraceGenerationResult>(buildLatestCitationsForTaskUrl(taskId));
}

export function getLatestEvidenceMapForTask(taskId: string): Promise<EvidenceMap> {
  return requestJson<EvidenceMap>(buildLatestEvidenceMapForTaskUrl(taskId));
}

export function getEvidenceMapForDraft(taskId: string, draftId: string): Promise<EvidenceMap> {
  return requestJson<EvidenceMap>(buildEvidenceMapForDraftUrl(taskId, draftId));
}

export function getLatestKnowledgeGraphForTask(taskId: string): Promise<KnowledgeGraphRead> {
  return requestJson<KnowledgeGraphRead>(buildLatestKnowledgeGraphForTaskUrl(taskId));
}

export function getKnowledgeGraphForDraft(taskId: string, draftId: string): Promise<KnowledgeGraphRead> {
  return requestJson<KnowledgeGraphRead>(buildKnowledgeGraphForDraftUrl(taskId, draftId));
}

export function rebuildKnowledgeGraphForDraft(
  taskId: string,
  draftId: string,
  payload: KnowledgeGraphRebuildRequest = {}
): Promise<KnowledgeGraphRebuildResult> {
  return requestJson<KnowledgeGraphRebuildResult>(buildRebuildKnowledgeGraphForDraftUrl(taskId, draftId), {
    method: "POST",
    body: JSON.stringify({
      force: payload.force ?? false,
      created_by: payload.created_by ?? "local-user"
    })
  });
}

export function getQualityReviewsForDraft(taskId: string, draftId: string): Promise<QualityReview[]> {
  return requestJson<QualityReview[]>(buildQualityReviewsForDraftUrl(taskId, draftId));
}

export function getLatestQualityReviewForTask(taskId: string): Promise<QualityReviewRunResult> {
  return requestJson<QualityReviewRunResult>(buildLatestQualityReviewForTaskUrl(taskId));
}

export function getHumanReviewsForDraft(taskId: string, draftId: string): Promise<HumanReviewRevision[]> {
  return requestJson<HumanReviewRevision[]>(buildHumanReviewsForDraftUrl(taskId, draftId));
}

export function getLatestHumanReviewForTask(taskId: string): Promise<HumanReviewApplyResult> {
  return requestJson<HumanReviewApplyResult>(buildLatestHumanReviewForTaskUrl(taskId));
}

export function getExportsForDraft(taskId: string, draftId: string): Promise<ReportExport[]> {
  return requestJson<ReportExport[]>(buildExportsForDraftUrl(taskId, draftId));
}

export function getLatestExportForTask(taskId: string): Promise<ReportExportCreateResult> {
  return requestJson<ReportExportCreateResult>(buildLatestExportForTaskUrl(taskId));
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

export function ingestSourceUrl(taskId: string, payload: SourceUrlCreateInput): Promise<SourceIngestionResult> {
  return requestJson<SourceIngestionResult>(`${buildSourcesForTaskUrl(taskId)}/url`, {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function ingestSourceBatch(taskId: string, sources: SourceUrlCreateInput[]): Promise<SourceBatchResult> {
  return requestJson<SourceBatchResult>(`${buildSourcesForTaskUrl(taskId)}/batch`, {
    method: "POST",
    body: JSON.stringify({ sources })
  });
}

export function discoverSources(taskId: string, payload: SourceDiscoveryRequest): Promise<SourceDiscoveryResult> {
  return requestJson<SourceDiscoveryResult>(buildSourceDiscoverUrl(taskId), {
    method: "POST",
    body: JSON.stringify({
      query: payload.query,
      freshness: payload.freshness ?? null,
      count: payload.count ?? 10,
      summary: payload.summary ?? true,
      created_by: payload.created_by ?? "local-user"
    })
  });
}

export function importDiscoveredSources(taskId: string, payload: SourceDiscoveryImportRequest): Promise<SourceDiscoveryImportResult> {
  return requestJson<SourceDiscoveryImportResult>(buildImportDiscoveredSourcesUrl(taskId), {
    method: "POST",
    body: JSON.stringify({
      candidates: payload.candidates.map((candidate) => ({
        candidate_id: candidate.candidate_id,
        source_type: candidate.source_type ?? "url",
        license_status: candidate.license_status ?? null,
        tier: candidate.tier ?? null,
        quality_confirmed: candidate.quality_confirmed ?? false
      })),
      created_by: payload.created_by ?? "local-user"
    })
  });
}

export function uploadSourceFile(taskId: string, formData: FormData): Promise<SourceIngestionResult> {
  return requestJson<SourceIngestionResult>(`${buildSourcesForTaskUrl(taskId)}/files`, {
    method: "POST",
    body: formData
  });
}

export function extractEvidence(taskId: string, payload: EvidenceExtractRequest = {}): Promise<EvidenceExtractionResult> {
  return requestJson<EvidenceExtractionResult>(buildEvidenceExtractUrl(taskId), {
    method: "POST",
    body: JSON.stringify({
      source_ids: payload.source_ids ?? null,
      force: payload.force ?? false,
      created_by: payload.created_by ?? "local-user"
    })
  });
}

export function generateReportDraft(taskId: string, payload: ReportDraftGenerateRequest = {}): Promise<ReportDraftGenerationResult> {
  return requestJson<ReportDraftGenerationResult>(buildDraftGenerateUrl(taskId), {
    method: "POST",
    body: JSON.stringify({
      force: payload.force ?? false,
      created_by: payload.created_by ?? "local-user",
      max_evidence_per_section: payload.max_evidence_per_section ?? 5
    })
  });
}

export function updateDraftChart(taskId: string, draftId: string, chartId: string, payload: DraftChartUpdateRequest): Promise<DraftChartUpdateResult> {
  return requestJson<DraftChartUpdateResult>(buildDraftChartUrl(taskId, draftId, chartId), {
    method: "PATCH",
    body: JSON.stringify({
      title: payload.title === undefined ? undefined : payload.title,
      chart_type: payload.chart_type === undefined ? undefined : payload.chart_type,
      description: payload.description === undefined ? undefined : payload.description,
      unit: payload.unit === undefined ? undefined : payload.unit,
      region: payload.region === undefined ? undefined : payload.region,
      time_range: payload.time_range === undefined ? undefined : payload.time_range,
      data_points: payload.data_points === undefined ? undefined : payload.data_points,
      interpretation: payload.interpretation === undefined ? undefined : payload.interpretation,
      edit_note: payload.edit_note === undefined ? undefined : payload.edit_note,
      edited_by: payload.edited_by ?? "local-user"
    })
  });
}

export function traceDraftCitations(
  taskId: string,
  draftId: string,
  payload: CitationTraceGenerateRequest = {}
): Promise<CitationTraceGenerationResult> {
  return requestJson<CitationTraceGenerationResult>(buildCitationTraceUrl(taskId, draftId), {
    method: "POST",
    body: JSON.stringify({
      force: payload.force ?? false,
      created_by: payload.created_by ?? "local-user"
    })
  });
}

export function runQualityReview(taskId: string, draftId: string, payload: QualityReviewRunRequest = {}): Promise<QualityReviewRunResult> {
  return requestJson<QualityReviewRunResult>(buildQualityReviewRunUrl(taskId, draftId), {
    method: "POST",
    body: JSON.stringify({
      force: payload.force ?? false,
      auto_trace: payload.auto_trace ?? true,
      created_by: payload.created_by ?? "local-user",
      min_citation_coverage_percent: payload.min_citation_coverage_percent ?? 85,
      min_direct_support_percent: payload.min_direct_support_percent ?? 60,
      max_weak_support_percent: payload.max_weak_support_percent ?? 30,
      min_quality_score: payload.min_quality_score ?? 75,
      allow_missing_evidence: payload.allow_missing_evidence ?? false,
      allow_source_unavailable: payload.allow_source_unavailable ?? false
    })
  });
}

export function applyHumanReview(taskId: string, draftId: string, payload: HumanReviewApplyRequest): Promise<HumanReviewApplyResult> {
  return requestJson<HumanReviewApplyResult>(buildHumanReviewApplyUrl(taskId, draftId), {
    method: "POST",
    body: JSON.stringify({
      reviewer_id: payload.reviewer_id ?? "local-user",
      revision_mode: payload.revision_mode ?? "section_rerun",
      section_id: payload.section_id ?? null,
      instruction: payload.instruction,
      quality_review_id: payload.quality_review_id ?? null,
      replacement_summary: payload.replacement_summary ?? null,
      replacement_claims: payload.replacement_claims ?? null,
      clear_missing_evidence_note: payload.clear_missing_evidence_note ?? true,
      created_by: payload.created_by ?? "local-user"
    })
  });
}

export function createReportExport(taskId: string, draftId: string, payload: ReportExportCreateRequest = {}): Promise<ReportExportCreateResult> {
  return requestJson<ReportExportCreateResult>(buildExportsForDraftUrl(taskId, draftId), {
    method: "POST",
    body: JSON.stringify({
      created_by: payload.created_by ?? "local-user",
      export_format: payload.export_format ?? "markdown_zip",
      require_quality_passed: payload.require_quality_passed ?? true,
      include_citations: payload.include_citations ?? true,
      include_quality_review: payload.include_quality_review ?? true,
      include_human_review: payload.include_human_review ?? true,
      include_evidence: payload.include_evidence ?? true,
      include_sources: payload.include_sources ?? true,
      include_evidence_map: payload.include_evidence_map ?? true,
      include_knowledge_graph: payload.include_knowledge_graph ?? true
    })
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

function isFormDataBody(body: BodyInit): boolean {
  return typeof FormData !== "undefined" && body instanceof FormData;
}

function withQuery(path: string, filters?: Record<string, string | null | undefined>): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters ?? {})) {
    if (value) {
      params.set(key, value);
    }
  }
  const query = params.toString();
  return query ? `${path}?${query}` : path;
}
