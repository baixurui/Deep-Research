import { expect, test } from "@playwright/test";

test("live smoke：前端页面和后端健康检查可访问", async ({ page, request }) => {
  const healthResponse = await request.get("/api/v1/health");
  expect(healthResponse.ok()).toBeTruthy();
  expect(await healthResponse.json()).toEqual({ status: "ok" });

  await page.goto("/research-tasks/new");

  await expect(page.getByRole("heading", { name: "创建行业研究任务" })).toBeVisible();
  await expect(page.getByRole("button", { name: "创建研究任务" })).toBeVisible();
  await expect(page.getByText("ChiefArchitect")).toBeVisible();
});
