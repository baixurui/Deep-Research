import { afterEach, describe, expect, it, vi } from "vitest";

import {
  buildAgentRunsForTaskUrl,
  buildCitationTraceUrl,
  buildCitationsForDraftUrl,
  buildDraftForTaskUrl,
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
  buildLatestExportForTaskUrl,
  buildLatestHumanReviewForTaskUrl,
  buildLatestQualityReviewForTaskUrl,
  buildLatestPlanForTaskUrl,
  buildPlanUrl,
  buildQualityReviewRunUrl,
  buildQualityReviewsForDraftUrl,
  buildReportTemplatesUrl,
  buildSourceDiscoverUrl,
  buildSourceDiscoveryCandidatesUrl,
  buildSourceDiscoveryRunsUrl,
  buildSourceDiscoverySuggestionsUrl,
  buildSourcesForTaskUrl,
  buildTasksUrl,
  buildTaskUrl,
  importDiscoveredSources,
  translateApiErrorMessage
} from "../../lib/api-client";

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

describe("source discovery API payloads", () => {
  it("passes manual quality confirmation when importing discovered sources", async () => {
    const fetchMock = vi.fn(async () => {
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
