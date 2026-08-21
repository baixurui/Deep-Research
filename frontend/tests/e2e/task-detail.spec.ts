import { expect, test } from "@playwright/test";

test("任务详情页展示任务信息、Shared Workspace 摘要和研究计划入口", async ({ page }) => {
  await page.goto("/research-tasks/TASK-2024-0847");

  await expect(page.getByText("TASK-2024-0847")).toBeVisible();
  await expect(page.getByText("WS-2024-0847-A")).toBeVisible();
  await expect(page.getByText("中国新能源汽车行业")).toBeVisible();
  await expect(page.getByText("Shared Workspace")).toBeVisible();
  await expect(page.getByText("来源池")).toBeVisible();
  await expect(page.getByText("证据池")).toBeVisible();
  await expect(page.getByText("草稿池")).toBeVisible();
  await expect(page.getByText("图表池")).toBeVisible();
  await expect(page.getByText("审核记录池")).toBeVisible();
  await expect(page.getByRole("link", { name: "查看研究计划" })).toBeVisible();
});
