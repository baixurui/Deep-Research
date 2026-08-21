import { describe, expect, it } from "vitest";

import { buildPlanUrl, buildTaskUrl } from "../../lib/api-client";

describe("api-client URL builders", () => {
  it("builds a research task URL", () => {
    expect(buildTaskUrl("task_001")).toBe("/api/v1/research-tasks/task_001");
  });

  it("builds a research plan URL", () => {
    expect(buildPlanUrl("plan_001")).toBe("/api/v1/research-plans/plan_001");
  });
});
