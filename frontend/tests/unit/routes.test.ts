import { describe, expect, it } from "vitest";

import { buildPlanConfirmationPath, buildTaskDraftPath, buildTaskIngestionPath, buildTaskKnowledgeGraphPath, buildTaskPath } from "../../lib/routes";

describe("frontend route builders", () => {
  it("builds task routes", () => {
    expect(buildTaskPath("task_001")).toBe("/research-tasks/task_001");
    expect(buildTaskIngestionPath("task_001")).toBe("/research-tasks/task_001/ingestion");
    expect(buildTaskDraftPath("task_001")).toBe("/research-tasks/task_001/draft");
    expect(buildTaskKnowledgeGraphPath("task_001")).toBe("/research-tasks/task_001/knowledge-graph");
  });

  it("builds plan confirmation routes", () => {
    expect(buildPlanConfirmationPath("plan_001")).toBe("/research-plans/plan_001/confirm");
  });
});
