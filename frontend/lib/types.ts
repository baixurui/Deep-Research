export type TaskStatus =
  | "created"
  | "planning"
  | "waiting_confirmation"
  | "ready_for_ingestion"
  | "ingesting"
  | "workspace_init_failed"
  | "needs_human_clarification"
  | "blocked_by_missing_input"
  | "cancelled";

export type ReportTemplateKey = "industry_entry" | "competitive_scan" | "policy_impact";

export type PlanStatus =
  | "draft"
  | "waiting_confirmation"
  | "confirmed"
  | "modified"
  | "terminated"
  | "needs_human_clarification"
  | "blocked_by_missing_input";

export type ConfirmationAction = "confirm" | "modify" | "terminate";

export type AgentRunStatus = "pending" | "running" | "succeeded" | "failed" | "cancelled";

export type WorkspaceInitStatus = "pending" | "initializing" | "ready" | "failed";

export type WorkspacePoolStatus = "empty" | "ready" | "active" | "blocked";

export type SourceType = "url" | "whitelist" | "file" | "official_api" | "authorized_database";

export type LicenseStatus = "public" | "authorized" | "user_uploaded" | "unknown" | "restricted";

export type AccessMethod = "web_fetch" | "upload" | "api" | "manual" | "download";

export type SourceTier = "tier_1" | "tier_2" | "tier_3" | "tier_4";

export type SourceStatus = "pending" | "processing" | "ready" | "duplicate" | "blocked" | "failed";

export type SourceDiscoveryProvider = "bocha";

export type SourceDiscoveryRunStatus = "completed" | "failed";

export type SourceDiscoveryCandidateStatus = "candidate" | "imported" | "duplicate" | "blocked" | "failed" | "skipped";

export type EvidenceType = "claim" | "metric" | "table_row" | "quote";

export type EvidenceStatus = "extracted" | "needs_review" | "approved" | "rejected";

export type ReportDraftStatus = "draft" | "ready" | "needs_evidence" | "failed";

export type CitationSupportStatus = "direct_support" | "weak_support" | "missing_evidence" | "source_unavailable";

export type QualityReviewStatus = "passed" | "needs_revision" | "blocked";

export type HumanReviewStatus = "applied" | "rejected";

export type HumanReviewRevisionMode = "section_rerun" | "manual_edit" | "mixed";

export type ExportFormat = "markdown_zip" | "docx_zip" | "pdf_zip" | "pptx_zip";

export type ExportStatus = "ready" | "failed";

export interface ResearchTaskCreateInput {
  industry_name: string;
  region: string;
  time_range: string;
  research_goal: string;
  target_audience: string;
  exclusion_scope: string;
  report_template?: ReportTemplateKey;
  created_by: string;
}

export interface ResearchTask extends ResearchTaskCreateInput {
  task_id: string;
  workspace_id: string | null;
  report_template: ReportTemplateKey;
  status: TaskStatus;
}

export interface ResearchTaskDeleteResult {
  task_id: string;
  status: "deleted";
  message: string;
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

export interface AgentRun {
  run_id: string;
  task_id: string;
  agent_id: string;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  status: AgentRunStatus;
  failure_reason: string | null;
  handoff_to: string | null;
  created_at: string;
  updated_at: string;
}

export interface SourceUrlCreateInput {
  source_url: string;
  source_type: Exclude<SourceType, "file">;
  source_name?: string | null;
  publisher?: string | null;
  published_at?: string | null;
  license_status: LicenseStatus;
  tier?: SourceTier | null;
  description?: string | null;
  created_by: string;
}

export interface ResearchSource {
  source_id: string;
  task_id: string;
  workspace_id: string;
  source_type: SourceType;
  source_name: string;
  source_url: string | null;
  normalized_url: string | null;
  publisher: string | null;
  published_at: string | null;
  collected_at: string;
  latest_collected_at: string;
  license_status: LicenseStatus;
  access_method: AccessMethod;
  checksum: string | null;
  tier: SourceTier;
  status: SourceStatus;
  failure_reason: string | null;
  description: string | null;
  duplicate_count: number;
  metadata: Record<string, unknown>;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface SourceIngestionResult {
  source: ResearchSource;
  artifact_ids: string[];
  duplicate_of_source_id: string | null;
}

export interface SourceBatchResult {
  results: SourceIngestionResult[];
}

export interface SourcePolicy {
  key: string;
  name: string;
  domains: string[];
  publisher: string;
  tier: SourceTier;
  license_status: LicenseStatus;
}

export interface SourcePolicyRead {
  supported_file_types: string[];
  max_file_size_mb: number;
  max_task_upload_mb: number;
  blocked_url_keywords: string[];
  whitelist_sources: SourcePolicy[];
}

export interface SourceDiscoveryRequest {
  query: string;
  freshness?: "oneDay" | "oneWeek" | "oneMonth" | "oneYear" | "noLimit" | null;
  count?: number;
  summary?: boolean;
  created_by?: string;
}

export interface SourceDiscoverySuggestion {
  task_id: string;
  report_template: ReportTemplateKey;
  template_name: string;
  template_version: string;
  suggested_query: string;
  query_examples: string[];
  recommended_subjects: string[];
  template_terms: string[];
  source_priorities: string[];
  boost_domains: string[];
  boost_queries: string[];
  search_focus: string;
}

export interface SourceDiscoveryRun {
  run_id: string;
  workspace_id: string;
  task_id: string;
  provider: SourceDiscoveryProvider;
  status: SourceDiscoveryRunStatus;
  query: string;
  freshness: string | null;
  requested_count: number;
  returned_count: number;
  imported_count: number;
  failed_count: number;
  search_summary: string | null;
  metadata: Record<string, unknown>;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface SourceDiscoveryCandidate {
  candidate_id: string;
  run_id: string;
  workspace_id: string;
  task_id: string;
  source_id: string | null;
  status: SourceDiscoveryCandidateStatus;
  title: string;
  url: string;
  normalized_url: string;
  site_name: string | null;
  snippet: string | null;
  summary: string | null;
  published_at: string | null;
  rank: number;
  score: number;
  source_tier_hint: SourceTier;
  license_status_hint: LicenseStatus;
  import_error: string | null;
  raw_candidate: Record<string, unknown>;
  metadata: Record<string, unknown>;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface SourceDiscoveryResult {
  task_id: string;
  run: SourceDiscoveryRun;
  candidates: SourceDiscoveryCandidate[];
}

export interface SourceDiscoveryImportItem {
  candidate_id: string;
  source_type?: Exclude<SourceType, "file">;
  license_status?: LicenseStatus | null;
  tier?: SourceTier | null;
  quality_confirmed?: boolean;
}

export interface SourceDiscoveryImportRequest {
  candidates: SourceDiscoveryImportItem[];
  created_by?: string;
}

export interface SourceDiscoveryImportResult {
  task_id: string;
  imported_count: number;
  duplicate_count: number;
  failed_count: number;
  results: SourceIngestionResult[];
  candidates: SourceDiscoveryCandidate[];
}

export interface ResearchEvidence {
  evidence_id: string;
  workspace_id: string;
  task_id: string;
  source_id: string;
  evidence_type: EvidenceType;
  subject: string;
  evidence_text: string;
  quote: string;
  metric_name: string | null;
  value_text: string | null;
  numeric_value: number | null;
  unit: string | null;
  region: string | null;
  time_range: string | null;
  source_location: string | null;
  confidence_score: number;
  status: EvidenceStatus;
  fingerprint: string;
  metadata: Record<string, unknown>;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface EvidenceExtractRequest {
  source_ids?: string[] | null;
  force?: boolean;
  created_by?: string;
}

export interface EvidenceExtractionResult {
  task_id: string;
  evidence_count: number;
  created_count: number;
  skipped_count: number;
  sources_scanned: number;
  sources_without_text: number;
  evidence: ResearchEvidence[];
}

export interface DraftClaim {
  claim_id: string;
  claim_type: string;
  claim_text: string;
  confidence: number;
  status: string;
  evidence_ids: string[];
}

export interface DraftSection {
  section_id: string;
  title: string;
  status: "ready" | "needs_evidence";
  summary: string;
  evidence_ids: string[];
  claims: DraftClaim[];
  missing_evidence_note: string | null;
  template_subjects?: string[];
  min_evidence?: number | null;
}

export interface DraftChartInterpretation {
  summary: string;
  key_observations: string[];
  review_notes: string[];
  data_profile: Record<string, unknown>;
  template_key?: string | null;
  template_name?: string | null;
  source_description?: string | null;
  generator_version?: string | null;
}

export type DraftChartType = "table" | "line" | "bar" | "network";

export interface DraftChartSuggestion {
  chart_id: string;
  artifact_id?: string | null;
  chart_type: DraftChartType | string;
  title: string;
  status: string;
  description: string;
  evidence_ids: string[];
  data_points: Array<Record<string, unknown>>;
  interpretation?: DraftChartInterpretation | null;
  asset_path?: string | null;
  data_path?: string | null;
  asset_checksum?: string | null;
  data_checksum?: string | null;
  preview_url?: string | null;
  data_url?: string | null;
  generated_at?: string | null;
  unit: string | null;
  region: string | null;
  time_range: string | null;
  report_template?: string | null;
  edit_revision?: number;
  last_edited_at?: string | null;
  last_edited_by?: string | null;
  edit_history?: Array<Record<string, unknown>>;
}

export interface ResearchReportDraft {
  draft_id: string;
  workspace_id: string;
  task_id: string;
  version: number;
  title: string;
  status: ReportDraftStatus;
  markdown: string;
  sections: DraftSection[];
  evidence_ids: string[];
  chart_suggestions: DraftChartSuggestion[];
  coverage: Record<string, unknown>;
  metadata: Record<string, unknown>;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface ReportDraftGenerateRequest {
  force?: boolean;
  created_by?: string;
  max_evidence_per_section?: number;
}

export interface ReportDraftGenerationResult {
  task_id: string;
  created: boolean;
  evidence_count: number;
  sections_ready_count: number;
  sections_needing_evidence_count: number;
  chart_count: number;
  draft: ResearchReportDraft;
}

export interface DraftChartDataPointUpdate {
  evidence_id?: string | null;
  included?: boolean;
  label?: string | null;
  value_text?: string | null;
  numeric_value?: number | null;
  unit?: string | null;
  region?: string | null;
  time_range?: string | null;
  source_name?: string | null;
  source_location?: string | null;
}

export interface DraftChartInterpretationUpdate {
  summary?: string | null;
  key_observations?: string[] | null;
  review_notes?: string[] | null;
}

export interface DraftChartUpdateRequest {
  title?: string | null;
  chart_type?: DraftChartType | null;
  description?: string | null;
  unit?: string | null;
  region?: string | null;
  time_range?: string | null;
  data_points?: DraftChartDataPointUpdate[] | null;
  interpretation?: DraftChartInterpretationUpdate | null;
  edit_note?: string | null;
  edited_by?: string;
}

export interface DraftChartUpdateResult {
  task_id: string;
  draft_id: string;
  chart_id: string;
  updated: boolean;
  chart: DraftChartSuggestion;
  draft: ResearchReportDraft;
}

export interface CitationTrace {
  citation_id: string;
  workspace_id: string;
  task_id: string;
  draft_id: string;
  evidence_id: string | null;
  source_id: string | null;
  citation_key: string;
  citation_label: string;
  section_id: string;
  section_title: string;
  claim_id: string;
  claim_type: string;
  claim_text: string;
  claim_status: string;
  support_status: CitationSupportStatus;
  support_score: number;
  support_reason: string;
  quote_excerpt: string | null;
  source_location: string | null;
  source_name: string | null;
  source_url: string | null;
  source_snapshot: Record<string, unknown>;
  evidence_snapshot: Record<string, unknown>;
  metadata: Record<string, unknown>;
  sort_order: number;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface CitationTraceGenerateRequest {
  force?: boolean;
  created_by?: string;
}

export interface CitationTraceGenerationResult {
  task_id: string;
  draft_id: string;
  created: boolean;
  citation_count: number;
  claim_count: number;
  cited_claim_count: number;
  direct_support_count: number;
  weak_support_count: number;
  missing_evidence_count: number;
  source_unavailable_count: number;
  citation_coverage_percent: number;
  direct_support_percent: number;
  traces: CitationTrace[];
}

export type EvidenceMapNodeType = "section" | "claim" | "evidence" | "source" | "gap";

export type EvidenceMapEdgeType = "section_claim" | "claim_evidence" | "claim_gap" | "evidence_source";

export interface EvidenceMapNode {
  node_id: string;
  node_type: EvidenceMapNodeType | string;
  entity_id: string | null;
  label: string;
  title: string;
  subtitle: string | null;
  status: string;
  score: number | null;
  group: string | null;
  metadata: Record<string, unknown>;
}

export interface EvidenceMapEdge {
  edge_id: string;
  source_node_id: string;
  target_node_id: string;
  edge_type: EvidenceMapEdgeType | string;
  status: string;
  label: string;
  score: number | null;
  metadata: Record<string, unknown>;
}

export interface EvidenceMapSummary {
  section_count: number;
  claim_count: number;
  evidence_count: number;
  source_count: number;
  gap_count: number;
  node_count: number;
  edge_count: number;
  direct_support_count: number;
  weak_support_count: number;
  missing_evidence_count: number;
  source_unavailable_count: number;
  untraced_edge_count: number;
  citation_coverage_percent: number;
  direct_support_percent: number;
}

export interface EvidenceMap {
  task_id: string;
  draft_id: string;
  draft_version: number;
  report_template: string | null;
  template_name: string | null;
  nodes: EvidenceMapNode[];
  edges: EvidenceMapEdge[];
  summary: EvidenceMapSummary;
}

export type KnowledgeGraphNodeType =
  | "task"
  | "draft"
  | "section"
  | "claim"
  | "chart"
  | "evidence"
  | "source"
  | "gap"
  | "industry"
  | "region"
  | "time_range"
  | "goal"
  | "audience"
  | "scope"
  | "template"
  | "entity"
  | "company"
  | "organization"
  | "policy"
  | "product"
  | "indicator"
  | "event"
  | "concept";

export type KnowledgeGraphEdgeType =
  | "task_context"
  | "task_draft"
  | "draft_base_map"
  | "section_claim"
  | "claim_evidence"
  | "claim_gap"
  | "evidence_source"
  | "draft_chart"
  | "chart_evidence"
  | "chart_indicator"
  | "section_concept"
  | "task_entity"
  | "draft_entity"
  | "section_entity"
  | "claim_entity"
  | "evidence_entity"
  | "source_entity"
  | "chart_entity"
  | "entity_related";

export interface KnowledgeGraphNode {
  node_id: string;
  node_type: KnowledgeGraphNodeType | string;
  entity_id: string | null;
  label: string;
  title: string;
  subtitle: string | null;
  status: string;
  score: number | null;
  group: string | null;
  aliases: string[];
  provenance: Array<Record<string, unknown>>;
  metadata: Record<string, unknown>;
}

export interface KnowledgeGraphEdge {
  edge_id: string;
  source_node_id: string;
  target_node_id: string;
  edge_type: KnowledgeGraphEdgeType | string;
  status: string;
  label: string;
  score: number | null;
  metadata: Record<string, unknown>;
}

export interface KnowledgeGraphTriple {
  triple_id: string;
  subject_node_id: string;
  subject_label: string;
  subject_type: KnowledgeGraphNodeType | string;
  predicate: KnowledgeGraphEdgeType | string;
  predicate_label: string;
  object_node_id: string;
  object_label: string;
  object_type: KnowledgeGraphNodeType | string;
  status: string;
  score: number | null;
  evidence_ids: string[];
  source_ids: string[];
  provenance: Array<Record<string, unknown>>;
  metadata: Record<string, unknown>;
}

export interface KnowledgeGraphSummary {
  section_count: number;
  claim_count: number;
  evidence_count: number;
  source_count: number;
  gap_count: number;
  context_count: number;
  chart_count: number;
  entity_count: number;
  concept_count: number;
  indicator_count: number;
  company_count: number;
  policy_count: number;
  product_count: number;
  event_count: number;
  node_count: number;
  edge_count: number;
  triple_count: number;
  relation_count: number;
  direct_support_count: number;
  weak_support_count: number;
  missing_evidence_count: number;
  source_unavailable_count: number;
  untraced_edge_count: number;
  citation_coverage_percent: number;
  direct_support_percent: number;
  entity_mention_count: number;
  chart_link_count: number;
  node_type_counts: Record<string, number>;
  relation_type_counts: Record<string, number>;
}

export interface KnowledgeGraphRead {
  task_id: string;
  draft_id: string;
  graph_id: string | null;
  draft_version: number;
  report_template: string | null;
  template_name: string | null;
  graph_version: string;
  graph_fingerprint: string;
  generated_at: string;
  enrichment_mode: string;
  warnings: string[];
  snapshot_artifact_id: string | null;
  snapshot_path: string | null;
  snapshot_svg_path: string | null;
  nodes: KnowledgeGraphNode[];
  edges: KnowledgeGraphEdge[];
  triples: KnowledgeGraphTriple[];
  summary: KnowledgeGraphSummary;
}

export interface KnowledgeGraphRebuildRequest {
  force?: boolean;
  created_by?: string;
}

export interface KnowledgeGraphRebuildResult {
  created: boolean;
  graph: KnowledgeGraphRead;
}

export interface QualityReviewCheck {
  check_id: string;
  name: string;
  status: "passed" | "warning" | "failed";
  severity: "warning" | "blocker";
  detail: string;
  recommendation: string;
  value?: number;
  threshold?: number;
}

export interface QualityReviewFinding {
  finding_id: string;
  severity: "warning" | "blocker";
  support_status: string;
  section_id: string | null;
  section_title: string | null;
  claim_id: string | null;
  claim_text: string;
  citation_label: string | null;
  evidence_id: string | null;
  source_id: string | null;
  source_name: string | null;
  source_location: string | null;
  reason: string;
  recommendation: string;
}

export interface QualitySectionReview {
  section_id: string;
  section_title: string;
  status: string;
  claim_count: number;
  citation_count: number;
  direct_support_count: number;
  weak_support_count: number;
  missing_evidence_count: number;
  source_unavailable_count: number;
  needs_evidence_note: string | null;
}

export interface QualityReviewAction {
  action_id: string;
  severity: "warning" | "blocker";
  title: string;
  description: string;
  related_check_id: string;
}

export interface QualityReview {
  review_id: string;
  workspace_id: string;
  task_id: string;
  draft_id: string;
  status: QualityReviewStatus;
  score: number;
  decision_reason: string;
  citation_coverage_percent: number;
  direct_support_percent: number;
  weak_support_percent: number;
  claim_count: number;
  citation_count: number;
  blocker_count: number;
  warning_count: number;
  input_fingerprint: string;
  thresholds: Record<string, unknown>;
  checks: QualityReviewCheck[];
  findings: QualityReviewFinding[];
  section_reviews: QualitySectionReview[];
  required_actions: QualityReviewAction[];
  metadata: Record<string, unknown>;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface QualityReviewRunRequest {
  force?: boolean;
  auto_trace?: boolean;
  created_by?: string;
  min_citation_coverage_percent?: number;
  min_direct_support_percent?: number;
  max_weak_support_percent?: number;
  min_quality_score?: number;
  allow_missing_evidence?: boolean;
  allow_source_unavailable?: boolean;
}

export interface QualityReviewRunResult {
  task_id: string;
  draft_id: string;
  created: boolean;
  review: QualityReview;
}

export interface HumanReviewRevision {
  revision_id: string;
  workspace_id: string;
  task_id: string;
  source_draft_id: string;
  result_draft_id: string | null;
  quality_review_id: string | null;
  status: HumanReviewStatus;
  revision_mode: HumanReviewRevisionMode;
  reviewer_id: string;
  section_id: string;
  instruction: string;
  original_section_snapshot: Record<string, unknown>;
  revised_section_snapshot: Record<string, unknown>;
  required_actions_snapshot: QualityReviewAction[];
  markdown_patch: string | null;
  change_summary: string;
  metadata: Record<string, unknown>;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface HumanReviewApplyRequest {
  reviewer_id?: string;
  revision_mode?: HumanReviewRevisionMode;
  section_id?: string | null;
  instruction: string;
  quality_review_id?: string | null;
  replacement_summary?: string | null;
  replacement_claims?: DraftClaim[] | null;
  clear_missing_evidence_note?: boolean;
  created_by?: string;
}

export interface HumanReviewApplyResult {
  task_id: string;
  source_draft_id: string;
  result_draft_id: string;
  created: boolean;
  revision: HumanReviewRevision;
  draft: ResearchReportDraft;
}

export interface ReportExport {
  export_id: string;
  workspace_id: string;
  task_id: string;
  draft_id: string;
  quality_review_id: string | null;
  human_review_id: string | null;
  status: ExportStatus;
  export_format: ExportFormat;
  package_path: string | null;
  package_size_bytes: number;
  package_checksum: string | null;
  manifest: Record<string, unknown>;
  included_artifacts: Array<Record<string, unknown>>;
  metadata: Record<string, unknown>;
  download_url: string | null;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface ReportExportCreateRequest {
  created_by?: string;
  export_format?: ExportFormat;
  require_quality_passed?: boolean;
  include_citations?: boolean;
  include_quality_review?: boolean;
  include_human_review?: boolean;
  include_evidence?: boolean;
  include_sources?: boolean;
  include_evidence_map?: boolean;
  include_knowledge_graph?: boolean;
}

export interface ReportExportCreateResult {
  task_id: string;
  draft_id: string;
  created: boolean;
  export: ReportExport;
}

export interface ResearchTaskSummary {
  task_id: string;
  workspace_id: string | null;
  industry_name: string;
  region: string;
  time_range: string;
  report_template: ReportTemplateKey;
  status: TaskStatus;
  created_at: string | null;
  updated_at: string | null;
  workflow_summary: ResearchTaskWorkflowSummary;
}

export interface ReportTemplateSection {
  section_id: string;
  title: string;
  subjects: string[];
  min_evidence: number;
}

export interface ReportChartRecipe {
  chart_id: string;
  chart_type: string;
  title: string;
  description: string;
  subjects: string[];
  numeric_only: boolean;
  min_points: number;
  limit: number;
  require_trend: boolean;
}

export interface ReportTemplate {
  key: ReportTemplateKey;
  name: string;
  description: string;
  title_suffix: string;
  version: string;
  recommended_subjects: string[];
  sections: ReportTemplateSection[];
  chart_recipe_ids: string[];
  chart_recipes: ReportChartRecipe[];
}

export interface TaskWorkflowCounts {
  source_count: number;
  ready_source_count: number;
  evidence_count: number;
  draft_count: number;
  chart_count: number;
  citation_count: number;
  quality_review_count: number;
  export_count: number;
  agent_run_count: number;
}

export interface TaskLatestObjects {
  plan_id: string | null;
  plan_status: PlanStatus | null;
  draft_id: string | null;
  draft_version: number | null;
  draft_status: ReportDraftStatus | null;
  quality_review_id: string | null;
  quality_review_status: QualityReviewStatus | null;
  quality_score: number | null;
  export_id: string | null;
  export_format: ExportFormat | null;
  export_status: ExportStatus | null;
}

export interface TaskWorkspaceSummary {
  init_status: WorkspaceInitStatus | null;
  source_pool_status: WorkspacePoolStatus | null;
  evidence_pool_status: WorkspacePoolStatus | null;
  draft_pool_status: WorkspacePoolStatus | null;
  chart_pool_status: WorkspacePoolStatus | null;
  review_record_status: WorkspacePoolStatus | null;
}

export type TaskWorkflowTarget = "task_detail" | "plan_confirmation" | "ingestion" | "draft";

export interface TaskNextStep {
  key: string;
  label: string;
  description: string;
  target: TaskWorkflowTarget;
  target_id: string | null;
  blocked: boolean;
}

export interface ResearchTaskWorkflowSummary {
  stage: string;
  stage_label: string;
  progress_percent: number;
  workspace: TaskWorkspaceSummary;
  counts: TaskWorkflowCounts;
  latest: TaskLatestObjects;
  next_step: TaskNextStep;
}

export interface ResearchPlanSummary {
  id: string;
  title: string;
}
