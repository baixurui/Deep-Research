import { describe, expect, it } from "vitest";

import { taskStatusLabel } from "../../lib/status";

describe("taskStatusLabel", () => {
  it("returns the Chinese label for waiting_confirmation", () => {
    expect(taskStatusLabel("waiting_confirmation")).toBe("等待确认");
  });

  it("returns the Chinese label for ready_for_ingestion", () => {
    expect(taskStatusLabel("ready_for_ingestion")).toBe("可进入资料接入");
  });
});
