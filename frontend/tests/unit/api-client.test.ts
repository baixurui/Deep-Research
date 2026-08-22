import { describe, expect, it } from "vitest";

import { buildLatestPlanForTaskUrl, buildPlanUrl, buildTaskUrl } from "../../lib/api-client";

describe("api-client URL builders", () => {
  it("builds a research task URL", () => {
    expect(buildTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001");
  });

  it("builds a research plan URL", () => {
    expect(buildPlanUrl("plan_001")).toBe("/api/v1/research-plans/plan_001");
  });

  it("builds a latest plan URL for a research task", () => {
    expect(buildLatestPlanForTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001/plans/latest");
  });
});
