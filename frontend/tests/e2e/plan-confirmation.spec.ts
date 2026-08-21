import { expect, test } from "@playwright/test";

test("研究计划确认页展示计划内容、六个 Agent 和分层操作区", async ({ page }) => {
  await page.goto("/research-plans/PLAN-2024-0847/confirm");

  await expect(page.getByRole("heading", { name: "研究计划确认" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "研究假设" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "报告大纲" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Agent 分工" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "阶段计划" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "交接对象" })).toBeVisible();

  for (const agent of ["ChiefArchitect", "DeepScout", "DataAnalyst", "CodeWizard", "LeadWriter", "CriticMaster"]) {
    await expect(page.getByText(agent)).toBeVisible();
  }

  await expect(page.getByText("主操作")).toBeVisible();
  await expect(page.getByRole("button", { name: "确认研究计划" })).toBeVisible();
  await expect(page.getByText("次操作")).toBeVisible();
  await expect(page.getByRole("button", { name: "提交修改意见" })).toBeVisible();
  await expect(page.getByText("危险操作")).toBeVisible();
  await expect(page.getByRole("button", { name: "终止任务" })).toBeVisible();
});
