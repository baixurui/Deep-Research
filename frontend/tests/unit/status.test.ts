import { describe, expect, it } from "vitest";

import {
  agentRunStatusBadgeClass,
  agentRunStatusLabel,
  citationSupportStatusBadgeClass,
  citationSupportStatusLabel,
  evidenceStatusBadgeClass,
  evidenceStatusLabel,
  evidenceTypeLabel,
  exportFormatLabel,
  exportStatusBadgeClass,
  exportStatusLabel,
  humanReviewRevisionModeLabel,
  humanReviewStatusBadgeClass,
  humanReviewStatusLabel,
  isPlanWaitingConfirmation,
  qualityReviewStatusBadgeClass,
  qualityReviewStatusLabel,
  reportDraftStatusBadgeClass,
  reportDraftStatusLabel,
  reportTemplateDescription,
  reportTemplateLabel,
  reportTemplateOptions,
  sourceDiscoveryCandidateStatusBadgeClass,
  sourceDiscoveryCandidateStatusLabel,
  sourceDiscoveryRunStatusLabel,
  sourceStatusLabel,
  taskStatusLabel,
  workspaceInitStatusLabel,
  workspacePoolStatusLabel
} from "../../lib/status";

describe("taskStatusLabel", () => {
  it("returns report template labels and descriptions", () => {
    expect(reportTemplateLabel("industry_entry")).toBe("行业进入研究");
    expect(reportTemplateLabel("competitive_scan")).toBe("竞品扫描");
    expect(reportTemplateLabel("policy_impact")).toBe("政策影响分析");
    expect(reportTemplateDescription("policy_impact")).toContain("政策基线");
    expect(reportTemplateOptions).toHaveLength(3);
  });

  it("returns the Chinese label for waiting_confirmation", () => {
    expect(taskStatusLabel("waiting_confirmation")).toBe("等待确认");
  });

  it("returns the Chinese label for ready_for_ingestion", () => {
    expect(taskStatusLabel("ready_for_ingestion")).toBe("可进入资料接入");
  });

  it("returns the Chinese label for ingesting", () => {
    expect(taskStatusLabel("ingesting")).toBe("资料接入中");
  });

  it("returns workspace initialization labels", () => {
    expect(workspaceInitStatusLabel("ready")).toBe("已就绪");
  });

  it("returns workspace pool status labels", () => {
    expect(workspacePoolStatusLabel("empty")).toBe("空");
  });

  it("identifies only waiting plans as needing confirmation", () => {
    expect(isPlanWaitingConfirmation("waiting_confirmation")).toBe(true);
    expect(isPlanWaitingConfirmation("confirmed")).toBe(false);
  });

  it("returns agent run labels and badge classes", () => {
    expect(agentRunStatusLabel("succeeded")).toBe("成功");
    expect(agentRunStatusLabel("failed")).toBe("失败");
    expect(agentRunStatusBadgeClass("running")).toContain("indigo");
  });

  it("returns source status labels", () => {
    expect(sourceStatusLabel("blocked")).toBe("已拦截");
  });

  it("returns source discovery labels and badge classes", () => {
    expect(sourceDiscoveryRunStatusLabel("completed")).toBe("已完成");
    expect(sourceDiscoveryCandidateStatusLabel("candidate")).toBe("候选");
    expect(sourceDiscoveryCandidateStatusLabel("imported")).toBe("已导入");
    expect(sourceDiscoveryCandidateStatusBadgeClass("imported")).toContain("emerald");
  });

  it("returns evidence labels and badge classes", () => {
    expect(evidenceTypeLabel("metric")).toBe("指标数据");
    expect(evidenceStatusLabel("needs_review")).toBe("需复核");
    expect(evidenceStatusBadgeClass("approved")).toContain("emerald");
  });

  it("returns report draft labels and badge classes", () => {
    expect(reportDraftStatusLabel("needs_evidence")).toBe("待补证");
    expect(reportDraftStatusLabel("ready")).toBe("可审阅");
    expect(reportDraftStatusBadgeClass("failed")).toContain("red");
  });

  it("returns citation support labels and badge classes", () => {
    expect(citationSupportStatusLabel("direct_support")).toBe("直接支撑");
    expect(citationSupportStatusLabel("missing_evidence")).toBe("无证据");
    expect(citationSupportStatusBadgeClass("source_unavailable")).toContain("rose");
  });

  it("returns quality review labels and badge classes", () => {
    expect(qualityReviewStatusLabel("passed")).toBe("通过");
    expect(qualityReviewStatusLabel("needs_revision")).toBe("需修订");
    expect(qualityReviewStatusLabel("blocked")).toBe("已阻断");
    expect(qualityReviewStatusBadgeClass("blocked")).toContain("red");
  });

  it("returns human review labels and badge classes", () => {
    expect(humanReviewStatusLabel("applied")).toBe("已应用");
    expect(humanReviewStatusBadgeClass("applied")).toContain("emerald");
    expect(humanReviewRevisionModeLabel("section_rerun")).toBe("章节重跑");
    expect(humanReviewRevisionModeLabel("manual_edit")).toBe("人工改写");
    expect(humanReviewRevisionModeLabel("mixed")).toBe("混合修订");
  });

  it("returns report export labels and badge classes", () => {
    expect(exportStatusLabel("ready")).toBe("可下载");
    expect(exportStatusLabel("failed")).toBe("导出失败");
    expect(exportStatusBadgeClass("ready")).toContain("emerald");
    expect(exportFormatLabel("markdown_zip")).toBe("Markdown ZIP");
    expect(exportFormatLabel("docx_zip")).toBe("DOCX 发布包");
    expect(exportFormatLabel("pdf_zip")).toBe("PDF 发布包");
    expect(exportFormatLabel("pptx_zip")).toBe("PPTX 汇报包");
  });
});
