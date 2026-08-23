import { afterEach, describe, expect, it, vi } from "vitest";

import {
  buildAgentRunsForTaskUrl,
  buildCitationTraceUrl,
  buildCitationsForDraftUrl,
  buildDraftForTaskUrl,
  buildDraftChartUrl,
  buildDraftChartDataUrl,
  buildDraftChartSvgUrl,
  buildDraftGenerateUrl,
  buildDraftsForTaskUrl,
  buildEvidenceExtractUrl,
  buildEvidenceForSourceUrl,
  buildEvidenceForTaskUrl,
  buildEvidenceMapForDraftUrl,
  buildExportDownloadUrl,
  buildExportsForDraftUrl,
  buildHumanReviewApplyUrl,
  buildHumanReviewsForDraftUrl,
  buildImportDiscoveredSourcesUrl,
  buildLatestDraftForTaskUrl,
  buildLatestCitationsForTaskUrl,
  buildLatestEvidenceMapForTaskUrl,
  buildLatestKnowledgeGraphForTaskUrl,
  buildLatestExportForTaskUrl,
  buildLatestHumanReviewForTaskUrl,
  buildLatestQualityReviewForTaskUrl,
  buildLatestPlanForTaskUrl,
  buildKnowledgeGraphForDraftUrl,
  buildPlanUrl,
  buildQualityReviewRunUrl,
  buildRebuildKnowledgeGraphForDraftUrl,
  buildQualityReviewsForDraftUrl,
  buildReportChartRecipesUrl,
  buildReportTemplatesUrl,
  buildSourceDiscoverUrl,
  buildSourceDiscoveryCandidatesUrl,
  buildSourceDiscoveryRunsUrl,
  buildSourceDiscoverySuggestionsUrl,
  buildSourcesForTaskUrl,
  buildTasksUrl,
  buildTaskUrl,
  createResearchTask,
  createReportExport,
  deleteResearchTask,
  getReportChartRecipes,
  importDiscoveredSources,
  rebuildKnowledgeGraphForDraft,
  translateApiErrorMessage,
  updateDraftChart
} from "../../lib/api-client";

type FetchLike = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api-client URL builders", () => {
  it("builds a research task URL", () => {
    expect(buildTasksUrl()).toBe("/api/v1/research-tasks");
    expect(buildTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001");
  });

  it("builds a report templates URL", () => {
    expect(buildReportTemplatesUrl()).toBe("/api/v1/report-templates");
  });

  it("builds report chart recipe URLs", () => {
    expect(buildReportChartRecipesUrl()).toBe("/api/v1/report-chart-recipes");
    expect(buildReportChartRecipesUrl(null)).toBe("/api/v1/report-chart-recipes");
    expect(buildReportChartRecipesUrl("policy_impact")).toBe("/api/v1/report-chart-recipes?report_template=policy_impact");
  });

  it("builds a research plan URL", () => {
    expect(buildPlanUrl("plan_001")).toBe("/api/v1/research-plans/plan_001");
  });

  it("builds a latest plan URL for a research task", () => {
    expect(buildLatestPlanForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/plans/latest");
  });

  it("builds an agent run URL for a research task", () => {
    expect(buildAgentRunsForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/agent-runs");
  });

  it("builds a source list URL for a research task", () => {
    expect(buildSourcesForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/sources");
    expect(buildSourceDiscoveryRunsUrl("task_001")).toBe("/api/v1/research-tasks/task_001/sources/discovery-runs");
    expect(buildSourceDiscoveryCandidatesUrl("task_001")).toBe("/api/v1/research-tasks/task_001/sources/discovery-candidates");
    expect(buildSourceDiscoverySuggestionsUrl("task_001")).toBe("/api/v1/research-tasks/task_001/sources/discovery-suggestions");
    expect(buildSourceDiscoverUrl("task_001")).toBe("/api/v1/research-tasks/task_001/sources/discover");
    expect(buildImportDiscoveredSourcesUrl("task_001")).toBe("/api/v1/research-tasks/task_001/sources/import-discovered");
  });

  it("builds evidence URLs for a research task and source", () => {
    expect(buildEvidenceForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/evidence");
    expect(buildEvidenceExtractUrl("task_001")).toBe("/api/v1/research-tasks/task_001/evidence/extract");
    expect(buildEvidenceForSourceUrl("task_001", "source_001")).toBe("/api/v1/research-tasks/task_001/sources/source_001/evidence");
  });

  it("builds report draft URLs for a research task", () => {
    expect(buildDraftsForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/drafts");
    expect(buildLatestDraftForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/drafts/latest");
    expect(buildDraftForTaskUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001");
    expect(buildDraftChartUrl("task_001", "draft_001", "chart_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/charts/chart_001");
    expect(buildDraftChartSvgUrl("task_001", "draft_001", "chart_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/charts/chart_001/svg");
    expect(buildDraftChartDataUrl("task_001", "draft_001", "chart_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/charts/chart_001/data");
    expect(buildDraftGenerateUrl("task_001")).toBe("/api/v1/research-tasks/task_001/drafts/generate");
  });

  it("builds citation trace URLs for a report draft", () => {
    expect(buildCitationsForDraftUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/citations");
    expect(buildCitationTraceUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/citations/trace");
    expect(buildLatestCitationsForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/citations/latest");
    expect(buildEvidenceMapForDraftUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/evidence-map");
    expect(buildLatestEvidenceMapForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/evidence-map/latest");
    expect(buildKnowledgeGraphForDraftUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/knowledge-graph");
    expect(buildLatestKnowledgeGraphForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/knowledge-graph/latest");
    expect(buildRebuildKnowledgeGraphForDraftUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/knowledge-graph/rebuild");
  });

  it("builds quality review URLs for a report draft", () => {
    expect(buildQualityReviewsForDraftUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/quality-reviews");
    expect(buildQualityReviewRunUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/quality-reviews/run");
    expect(buildLatestQualityReviewForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/quality-reviews/latest");
  });

  it("builds human review URLs for a report draft", () => {
    expect(buildHumanReviewsForDraftUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/human-reviews");
    expect(buildHumanReviewApplyUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/human-reviews/apply");
    expect(buildLatestHumanReviewForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/human-reviews/latest");
  });

  it("builds report export URLs for a report draft", () => {
    expect(buildExportsForDraftUrl("task_001", "draft_001")).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/exports");
    expect(buildLatestExportForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/exports/latest");
    expect(buildExportDownloadUrl("task_001", "export_001")).toBe("/api/v1/research-tasks/task_001/exports/export_001/download");
  });
});

describe("api-client base URL selection", () => {
  it("uses the public backend URL in the browser when configured", async () => {
    const previousPublicApiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL;
    process.env.NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:8012";
    vi.stubGlobal("window", {});
    const fetchMock = vi.fn<FetchLike>(async () => {
      return new Response(
        JSON.stringify({
          task_id: "task_001",
          workspace_id: "workspace_001",
          industry_name: "Industry",
          region: "Region",
          time_range: "2024-2026",
          report_template: "industry_entry",
          status: "planning",
          created_at: "2026-08-23T00:00:00Z",
          updated_at: "2026-08-23T00:00:00Z"
        }),
        { status: 201, headers: { "Content-Type": "application/json" } }
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    try {
      await createResearchTask({
        industry_name: "Industry",
        region: "Region",
        time_range: "2024-2026",
        research_goal: "Goal",
        target_audience: "Audience",
        exclusion_scope: "Scope",
        report_template: "industry_entry",
        created_by: "local-user"
      });

      expect(fetchMock.mock.calls[0][0]).toBe("http://127.0.0.1:8012/api/v1/research-tasks");
    } finally {
      if (previousPublicApiBaseUrl === undefined) {
        delete process.env.NEXT_PUBLIC_API_BASE_URL;
      } else {
        process.env.NEXT_PUBLIC_API_BASE_URL = previousPublicApiBaseUrl;
      }
    }
  });
});

describe("report export API payloads", () => {
  it("passes evidence map snapshot options when creating exports", async () => {
    const fetchMock = vi.fn<FetchLike>(async () => {
      return new Response(
        JSON.stringify({
          task_id: "task_001",
          draft_id: "draft_001",
          created: true,
          export: {
            export_id: "export_001",
            workspace_id: "workspace_001",
            task_id: "task_001",
            draft_id: "draft_001",
            quality_review_id: null,
            human_review_id: null,
            status: "ready",
            export_format: "markdown_zip",
            package_path: "storage/exports/export.zip",
            package_size_bytes: 1,
            package_checksum: "abc",
            manifest: {},
            included_artifacts: [],
            metadata: {},
            download_url: null,
            created_by: "local-user",
            created_at: "2026-08-23T00:00:00Z",
            updated_at: "2026-08-23T00:00:00Z"
          }
        }),
        { status: 201, headers: { "Content-Type": "application/json" } }
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    await createReportExport("task_001", "draft_001", {
      require_quality_passed: false,
      include_evidence_map: false,
      include_knowledge_graph: false
    });

    const requestBody = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(requestBody).toMatchObject({
      require_quality_passed: false,
      include_evidence_map: false,
      include_knowledge_graph: false
    });
  });
});

describe("research task delete API", () => {
  it("sends a DELETE request when permanently deleting a task", async () => {
    const fetchMock = vi.fn<FetchLike>(async () => {
      return new Response(JSON.stringify({ task_id: "task_001", status: "deleted", message: "research task permanently deleted" }), {
        status: 200,
        headers: { "Content-Type": "application/json" }
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    const result = await deleteResearchTask("task_001");

    const requestUrl = new URL(String(fetchMock.mock.calls[0][0]));
    expect(`${requestUrl.pathname}${requestUrl.search}`).toBe("/api/v1/research-tasks/task_001");
    expect(fetchMock.mock.calls[0][1]?.method).toBe("DELETE");
    expect(result.status).toBe("deleted");
  });
});

describe("report chart recipe API", () => {
  it("loads chart recipes with an optional report template filter", async () => {
    const fetchMock = vi.fn<FetchLike>(async () => {
      return new Response(
        JSON.stringify([
          {
            chart_id: "policy_impact_network",
            chart_type: "network",
            title: "政策影响路径图草稿",
            description: "连接政策监管、市场规模、竞争格局和基础设施证据，展示影响路径。",
            subjects: ["政策监管"],
            numeric_only: false,
            min_points: 2,
            limit: 10,
            require_trend: false
          }
        ]),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    const recipes = await getReportChartRecipes("policy_impact");

    const requestUrl = new URL(String(fetchMock.mock.calls[0][0]));
    expect(`${requestUrl.pathname}${requestUrl.search}`).toBe("/api/v1/report-chart-recipes?report_template=policy_impact");
    expect(recipes[0].chart_id).toBe("policy_impact_network");
  });
});

describe("report chart edit API", () => {
  it("passes chart edit payloads to the draft chart endpoint", async () => {
    const fetchMock = vi.fn<FetchLike>(async () => {
      return new Response(
        JSON.stringify({
          task_id: "task_001",
          draft_id: "draft_001",
          chart_id: "chart_001",
          updated: true,
          chart: {
            chart_id: "chart_001",
            chart_type: "bar",
            title: "更新后的图表",
            status: "ready",
            description: "更新后的说明",
            evidence_ids: ["evidence_001"],
            data_points: [],
            interpretation: {},
            unit: null,
            region: null,
            time_range: null,
            edit_revision: 1,
            last_edited_at: "2026-08-23T00:00:00Z",
            last_edited_by: "local-user",
            edit_history: []
          },
          draft: {
            draft_id: "draft_001",
            workspace_id: "workspace_001",
            task_id: "task_001",
            version: 1,
            title: "报告初稿",
            status: "ready",
            markdown: "",
            sections: [],
            evidence_ids: [],
            chart_suggestions: [],
            coverage: {},
            metadata: {},
            created_by: "local-user",
            created_at: "2026-08-23T00:00:00Z",
            updated_at: "2026-08-23T00:00:00Z"
          }
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    await updateDraftChart("task_001", "draft_001", "chart_001", {
      title: "更新后的图表",
      chart_type: "bar",
      interpretation: { summary: "人工解读" },
      data_points: [{ evidence_id: "evidence_001", included: true, label: "指标 A", numeric_value: 12 }],
      edit_note: "用于汇报前复核"
    });

    const requestUrl = new URL(String(fetchMock.mock.calls[0][0]));
    const requestBody = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(`${requestUrl.pathname}${requestUrl.search}`).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/charts/chart_001");
    expect(fetchMock.mock.calls[0][1]?.method).toBe("PATCH");
    expect(requestBody).toMatchObject({
      title: "更新后的图表",
      chart_type: "bar",
      interpretation: { summary: "人工解读" },
      edit_note: "用于汇报前复核",
      edited_by: "local-user"
    });
    expect(requestBody.data_points[0]).toMatchObject({ evidence_id: "evidence_001", included: true, label: "指标 A", numeric_value: 12 });
  });
});

describe("source discovery API payloads", () => {
  it("passes manual quality confirmation when importing discovered sources", async () => {
    const fetchMock = vi.fn<FetchLike>(async () => {
      return new Response(JSON.stringify({ task_id: "task_001", imported_count: 0, duplicate_count: 0, failed_count: 0, results: [], candidates: [] }), {
        status: 201,
        headers: { "Content-Type": "application/json" }
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    await importDiscoveredSources("task_001", {
      candidates: [
        {
          candidate_id: "candidate_001",
          source_type: "url",
          license_status: "public",
          tier: "tier_3",
          quality_confirmed: true
        }
      ],
      created_by: "user-1"
    });

    const requestBody = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(requestBody.candidates[0]).toMatchObject({
      candidate_id: "candidate_001",
      quality_confirmed: true
    });
  });
});

describe("knowledge graph API payloads", () => {
  it("passes rebuild options to the knowledge graph endpoint", async () => {
    const fetchMock = vi.fn<FetchLike>(async () => {
      return new Response(
        JSON.stringify({
          created: true,
          graph: {
            task_id: "task_001",
            draft_id: "draft_001",
            draft_version: 1,
            report_template: "industry_entry",
            template_name: "行业研究",
            graph_version: "knowledge_graph_triples_v1",
            graph_fingerprint: "fingerprint",
            generated_at: "2026-08-23T00:00:00Z",
            enrichment_mode: "rule_based",
            warnings: [],
            snapshot_artifact_id: null,
            snapshot_path: null,
            snapshot_svg_path: null,
            nodes: [],
            edges: [],
            triples: [],
            summary: {
              section_count: 0,
              claim_count: 0,
              evidence_count: 0,
              source_count: 0,
              gap_count: 0,
              context_count: 0,
              chart_count: 0,
              entity_count: 0,
              concept_count: 0,
              indicator_count: 0,
              company_count: 0,
              policy_count: 0,
              product_count: 0,
              event_count: 0,
              node_count: 0,
              edge_count: 0,
              triple_count: 0,
              relation_count: 0,
              direct_support_count: 0,
              weak_support_count: 0,
              missing_evidence_count: 0,
              source_unavailable_count: 0,
              untraced_edge_count: 0,
              citation_coverage_percent: 0,
              direct_support_percent: 0,
              entity_mention_count: 0,
              chart_link_count: 0,
              node_type_counts: {},
              relation_type_counts: {}
            }
          }
        }),
        { status: 201, headers: { "Content-Type": "application/json" } }
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    await rebuildKnowledgeGraphForDraft("task_001", "draft_001", { force: true, created_by: "graph-user" });

    const requestUrl = new URL(String(fetchMock.mock.calls[0][0]));
    const requestBody = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(`${requestUrl.pathname}${requestUrl.search}`).toBe("/api/v1/research-tasks/task_001/drafts/draft_001/knowledge-graph/rebuild");
    expect(requestBody).toMatchObject({
      force: true,
      created_by: "graph-user"
    });
  });
});

describe("translateApiErrorMessage", () => {
  it("translates backend workspace errors to Chinese", () => {
    expect(translateApiErrorMessage("Shared Workspace is not ready", 409)).toBe("共享工作区尚未就绪，请稍后重试或返回任务详情检查工作区状态。");
    expect(translateApiErrorMessage("Error: Shared Workspace is not initialized", 409)).toBe("共享工作区尚未初始化，请返回任务详情检查工作区状态。");
    expect(translateApiErrorMessage("Shared workspace not found", 404)).toBe("未找到共享工作区。");
    expect(translateApiErrorMessage("Evidence extraction failed", 500)).toBe("证据抽取失败，请稍后重试。");
    expect(translateApiErrorMessage("Report draft generation failed", 500)).toBe("报告初稿生成失败，请稍后重试。");
    expect(translateApiErrorMessage("Citation trace generation failed", 500)).toBe("引用溯源生成失败，请稍后重试。");
    expect(translateApiErrorMessage("Quality review failed", 500)).toBe("质量门禁运行失败，请稍后重试。");
    expect(translateApiErrorMessage("Human review failed", 500)).toBe("人审修订失败，请稍后重试。");
    expect(translateApiErrorMessage("Report export failed", 500)).toBe("版本导出失败，请稍后重试。");
    expect(translateApiErrorMessage("Report export not found", 404)).toBe("未找到版本导出记录。");
  });

  it("translates browser and unknown English errors without leaking raw messages", () => {
    expect(translateApiErrorMessage("TypeError: Failed to fetch")).toBe("网络请求失败，请检查后端服务是否可用。");
    expect(translateApiErrorMessage("Unexpected token '<'", 500)).toBe("服务器内部错误，请稍后重试。");
  });

  it("translates Bocha source discovery errors", () => {
    expect(translateApiErrorMessage("BOCHA_API_KEY is required", 500)).toBe("缺少博查 API Key，请检查后端环境变量。");
    expect(translateApiErrorMessage("Bocha search request failed", 502)).toBe("博查搜索请求失败，请稍后重试。");
    expect(translateApiErrorMessage("Source discovery failed", 500)).toBe("资料发现失败，请稍后重试。");
  });

  it("translates validation detail arrays to Chinese", () => {
    expect(
      translateApiErrorMessage(
        [
          {
            loc: ["body", "industry_name"],
            msg: "Field required",
            type: "missing"
          }
        ],
        422
      )
    ).toBe("研究行业：必填项缺失");
  });
});
