import { describe, expect, it } from "vitest";

import { buildPlanConfirmationPath, buildTaskDraftPath, buildTaskIngestionPath, buildTaskPath } from "../../lib/routes";

describe("frontend route builders", () => {
  it("builds task routes", () => {
    expect(buildTaskPath("task_001")).toBe("/research-tasks/task_001");
    expect(buildTaskIngestionPath("task_001")).toBe("/research-tasks/task_001/ingestion");
    expect(buildTaskDraftPath("task_001")).toBe("/research-tasks/task_001/draft");
  });

  it("builds plan confirmation routes", () => {
    expect(buildPlanConfirmationPath("plan_001")).toBe("/research-plans/plan_001/confirm");
  });
});
