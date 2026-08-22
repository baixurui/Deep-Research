import { expect, test } from "@playwright/test";

test("任务详情页展示真实任务信息、Shared Workspace 摘要和计划状态", async ({ page, request }) => {
  const payload = {
    industry_name: "新能源汽车行业",
    region: "中国大陆",
    time_range: "2024-2026",
    research_goal: "评估市场规模、竞争格局及未来进入机会。",
    target_audience: "投资委员会成员、行业分析师",
    exclusion_scope: "不涉及海外市场",
    created_by: "e2e-user"
  };
  const response = await request.post("/api/v1/research-tasks", { data: payload });
  expect(response.ok()).toBeTruthy();
  const task = (await response.json()) as { task_id: string; workspace_id: string };

  await page.goto(`/research-tasks/${task.task_id}`);

  await expect(page.getByText(task.task_id, { exact: true })).toBeVisible();
  await expect(page.getByText(task.workspace_id, { exact: true }).first()).toBeVisible();
  await expect(page.getByRole("heading", { name: payload.industry_name })).toBeVisible();
  await expect(page.getByText("Shared Workspace")).toBeVisible();
  await expect(page.getByText("来源池")).toBeVisible();
  await expect(page.getByText("证据池")).toBeVisible();
  await expect(page.getByText("草稿池")).toBeVisible();
  await expect(page.getByText("图表池")).toBeVisible();
  await expect(page.getByText("审核记录池")).toBeVisible();
  await expect(page.getByText("暂无研究计划")).toBeVisible();
});
