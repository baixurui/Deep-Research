import type {
  AgentRunStatus,
  CitationSupportStatus,
  EvidenceStatus,
  EvidenceType,
  ExportFormat,
  ExportStatus,
  HumanReviewRevisionMode,
  HumanReviewStatus,
  LicenseStatus,
  PlanStatus,
  QualityReviewStatus,
  ReportDraftStatus,
  ReportTemplateKey,
  SourceDiscoveryCandidateStatus,
  SourceDiscoveryRunStatus,
  SourceStatus,
  SourceTier,
  SourceType,
  TaskStatus,
  WorkspaceInitStatus,
  WorkspacePoolStatus
} from "./types";

export const reportTemplateOptions: Array<{
  key: ReportTemplateKey;
  label: string;
  description: string;
  subjects: string[];
}> = [
  {
    key: "industry_entry",
    label: "行业进入研究",
    description: "评估市场空间、竞争格局、政策约束、产业链基础和进入机会。",
    subjects: ["市场", "竞争", "政策", "机会"]
  },
  {
    key: "competitive_scan",
    label: "竞品扫描",
    description: "聚焦玩家分层、定位差异、能力对比、渠道生态和竞争风险。",
    subjects: ["玩家", "定位", "能力", "风险"]
  },
  {
    key: "policy_impact",
    label: "政策影响分析",
    description: "拆解政策基线、合规边界、市场节奏、竞争门槛和响应策略。",
    subjects: ["政策", "合规", "影响", "响应"]
  }
];

const reportTemplateLabels: Record<ReportTemplateKey, string> = Object.fromEntries(
  reportTemplateOptions.map((template) => [template.key, template.label])
) as Record<ReportTemplateKey, string>;

const reportTemplateDescriptions: Record<ReportTemplateKey, string> = Object.fromEntries(
  reportTemplateOptions.map((template) => [template.key, template.description])
) as Record<ReportTemplateKey, string>;

const taskStatusLabels: Record<TaskStatus, string> = {
  created: "已创建",
  planning: "规划中",
  waiting_confirmation: "等待确认",
  ready_for_ingestion: "可进入资料接入",
  ingesting: "资料接入中",
  workspace_init_failed: "工作区初始化失败",
  needs_human_clarification: "需要人工澄清",
  blocked_by_missing_input: "缺少输入",
  cancelled: "已取消"
};

const taskStatusDescriptions: Record<TaskStatus, string> = {
  created: "等待共享工作区初始化。",
  planning: "ChiefArchitect 正在生成研究计划。",
  waiting_confirmation: "研究计划已生成，请确认后进入下一阶段。",
  ready_for_ingestion: "计划已确认，可进入资料接入阶段。",
  ingesting: "来源池已有资料，正在形成规范化文档。",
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
  ingesting: "bg-cyan-50 text-cyan-700",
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

const agentRunStatusLabels: Record<AgentRunStatus, string> = {
  pending: "待运行",
  running: "运行中",
  succeeded: "成功",
  failed: "失败",
  cancelled: "已取消"
};

const agentRunStatusBadgeClasses: Record<AgentRunStatus, string> = {
  pending: "bg-slate-100 text-slate-600",
  running: "bg-indigo-50 text-indigo-700",
  succeeded: "bg-emerald-50 text-emerald-700",
  failed: "bg-red-50 text-red-700",
  cancelled: "bg-slate-100 text-slate-500"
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

const sourceStatusLabels: Record<SourceStatus, string> = {
  pending: "待处理",
  processing: "处理中",
  ready: "可用",
  duplicate: "重复",
  blocked: "已拦截",
  failed: "失败"
};

const sourceStatusBadgeClasses: Record<SourceStatus, string> = {
  pending: "bg-slate-100 text-slate-600",
  processing: "bg-cyan-50 text-cyan-700",
  ready: "bg-emerald-50 text-emerald-700",
  duplicate: "bg-blue-50 text-blue-700",
  blocked: "bg-red-50 text-red-700",
  failed: "bg-rose-50 text-rose-700"
};

const sourceDiscoveryRunStatusLabels: Record<SourceDiscoveryRunStatus, string> = {
  completed: "已完成",
  failed: "发现失败"
};

const sourceDiscoveryCandidateStatusLabels: Record<SourceDiscoveryCandidateStatus, string> = {
  candidate: "候选",
  imported: "已导入",
  duplicate: "重复",
  blocked: "已拦截",
  failed: "失败",
  skipped: "已跳过"
};

const sourceDiscoveryCandidateStatusBadgeClasses: Record<SourceDiscoveryCandidateStatus, string> = {
  candidate: "bg-indigo-50 text-indigo-700",
  imported: "bg-emerald-50 text-emerald-700",
  duplicate: "bg-blue-50 text-blue-700",
  blocked: "bg-red-50 text-red-700",
  failed: "bg-rose-50 text-rose-700",
  skipped: "bg-slate-100 text-slate-500"
};

const sourceTypeLabels: Record<SourceType, string> = {
  url: "指定 URL",
  whitelist: "白名单来源",
  file: "上传文件",
  official_api: "官方 API",
  authorized_database: "授权数据库"
};

const sourceTierLabels: Record<SourceTier, string> = {
  tier_1: "Tier 1",
  tier_2: "Tier 2",
  tier_3: "Tier 3",
  tier_4: "Tier 4"
};

const licenseStatusLabels: Record<LicenseStatus, string> = {
  public: "公开",
  authorized: "已授权",
  user_uploaded: "用户上传",
  unknown: "未知",
  restricted: "受限"
};

const evidenceTypeLabels: Record<EvidenceType, string> = {
  claim: "事实判断",
  metric: "指标数据",
  table_row: "表格行",
  quote: "原文摘录"
};

const evidenceStatusLabels: Record<EvidenceStatus, string> = {
  extracted: "已抽取",
  needs_review: "需复核",
  approved: "已确认",
  rejected: "已驳回"
};

const evidenceStatusBadgeClasses: Record<EvidenceStatus, string> = {
  extracted: "bg-blue-50 text-blue-700",
  needs_review: "bg-amber-50 text-amber-700",
  approved: "bg-emerald-50 text-emerald-700",
  rejected: "bg-red-50 text-red-700"
};

const reportDraftStatusLabels: Record<ReportDraftStatus, string> = {
  draft: "草稿",
  ready: "可审阅",
  needs_evidence: "待补证",
  failed: "生成失败"
};

const reportDraftStatusBadgeClasses: Record<ReportDraftStatus, string> = {
  draft: "bg-slate-100 text-slate-600",
  ready: "bg-emerald-50 text-emerald-700",
  needs_evidence: "bg-amber-50 text-amber-700",
  failed: "bg-red-50 text-red-700"
};

const citationSupportStatusLabels: Record<CitationSupportStatus, string> = {
  direct_support: "直接支撑",
  weak_support: "弱证据",
  missing_evidence: "无证据",
  source_unavailable: "来源不可复查"
};

const citationSupportStatusBadgeClasses: Record<CitationSupportStatus, string> = {
  direct_support: "bg-emerald-50 text-emerald-700",
  weak_support: "bg-amber-50 text-amber-700",
  missing_evidence: "bg-red-50 text-red-700",
  source_unavailable: "bg-rose-50 text-rose-700"
};

const qualityReviewStatusLabels: Record<QualityReviewStatus, string> = {
  passed: "通过",
  needs_revision: "需修订",
  blocked: "已阻断"
};

const qualityReviewStatusBadgeClasses: Record<QualityReviewStatus, string> = {
  passed: "bg-emerald-50 text-emerald-700",
  needs_revision: "bg-amber-50 text-amber-700",
  blocked: "bg-red-50 text-red-700"
};

const humanReviewStatusLabels: Record<HumanReviewStatus, string> = {
  applied: "已应用",
  rejected: "已驳回"
};

const humanReviewStatusBadgeClasses: Record<HumanReviewStatus, string> = {
  applied: "bg-emerald-50 text-emerald-700",
  rejected: "bg-slate-100 text-slate-500"
};

const humanReviewRevisionModeLabels: Record<HumanReviewRevisionMode, string> = {
  section_rerun: "章节重跑",
  manual_edit: "人工改写",
  mixed: "混合修订"
};

const exportStatusLabels: Record<ExportStatus, string> = {
  ready: "可下载",
  failed: "导出失败"
};

const exportStatusBadgeClasses: Record<ExportStatus, string> = {
  ready: "bg-emerald-50 text-emerald-700",
  failed: "bg-red-50 text-red-700"
};

const exportFormatLabels: Record<ExportFormat, string> = {
  markdown_zip: "Markdown ZIP",
  docx_zip: "DOCX 发布包",
  pdf_zip: "PDF 发布包",
  pptx_zip: "PPTX 汇报包"
};

export function reportTemplateLabel(template: ReportTemplateKey): string {
  return reportTemplateLabels[template];
}

export function reportTemplateDescription(template: ReportTemplateKey): string {
  return reportTemplateDescriptions[template];
}

export function isReportTemplateKey(value: unknown): value is ReportTemplateKey {
  return value === "industry_entry" || value === "competitive_scan" || value === "policy_impact";
}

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

export function agentRunStatusLabel(status: AgentRunStatus): string {
  return agentRunStatusLabels[status];
}

export function agentRunStatusBadgeClass(status: AgentRunStatus): string {
  return agentRunStatusBadgeClasses[status];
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

export function sourceStatusLabel(status: SourceStatus): string {
  return sourceStatusLabels[status];
}

export function sourceStatusBadgeClass(status: SourceStatus): string {
  return sourceStatusBadgeClasses[status];
}

export function sourceDiscoveryRunStatusLabel(status: SourceDiscoveryRunStatus): string {
  return sourceDiscoveryRunStatusLabels[status];
}

export function sourceDiscoveryCandidateStatusLabel(status: SourceDiscoveryCandidateStatus): string {
  return sourceDiscoveryCandidateStatusLabels[status];
}

export function sourceDiscoveryCandidateStatusBadgeClass(status: SourceDiscoveryCandidateStatus): string {
  return sourceDiscoveryCandidateStatusBadgeClasses[status];
}

export function sourceTypeLabel(type: SourceType): string {
  return sourceTypeLabels[type];
}

export function sourceTierLabel(tier: SourceTier): string {
  return sourceTierLabels[tier];
}

export function licenseStatusLabel(status: LicenseStatus): string {
  return licenseStatusLabels[status];
}

export function evidenceTypeLabel(type: EvidenceType): string {
  return evidenceTypeLabels[type];
}

export function evidenceStatusLabel(status: EvidenceStatus): string {
  return evidenceStatusLabels[status];
}

export function evidenceStatusBadgeClass(status: EvidenceStatus): string {
  return evidenceStatusBadgeClasses[status];
}

export function reportDraftStatusLabel(status: ReportDraftStatus): string {
  return reportDraftStatusLabels[status];
}

export function reportDraftStatusBadgeClass(status: ReportDraftStatus): string {
  return reportDraftStatusBadgeClasses[status];
}

export function citationSupportStatusLabel(status: CitationSupportStatus): string {
  return citationSupportStatusLabels[status];
}

export function citationSupportStatusBadgeClass(status: CitationSupportStatus): string {
  return citationSupportStatusBadgeClasses[status];
}

export function qualityReviewStatusLabel(status: QualityReviewStatus): string {
  return qualityReviewStatusLabels[status];
}

export function qualityReviewStatusBadgeClass(status: QualityReviewStatus): string {
  return qualityReviewStatusBadgeClasses[status];
}

export function humanReviewStatusLabel(status: HumanReviewStatus): string {
  return humanReviewStatusLabels[status];
}

export function humanReviewStatusBadgeClass(status: HumanReviewStatus): string {
  return humanReviewStatusBadgeClasses[status];
}

export function humanReviewRevisionModeLabel(mode: HumanReviewRevisionMode): string {
  return humanReviewRevisionModeLabels[mode];
}

export function exportStatusLabel(status: ExportStatus): string {
  return exportStatusLabels[status];
}

export function exportStatusBadgeClass(status: ExportStatus): string {
  return exportStatusBadgeClasses[status];
}

export function exportFormatLabel(format: ExportFormat): string {
  return exportFormatLabels[format];
}
