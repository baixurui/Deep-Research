import { expect, test } from "@playwright/test";

test("live smoke：前端页面和后端健康检查可访问", async ({ page, request }) => {
  const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

  const healthResponse = await request.get(`${apiBaseUrl}/api/v1/health`);
  expect(healthResponse.ok()).toBeTruthy();
  await expect(healthResponse).toHaveJSON({ status: "ok" });

  await page.goto("/research-tasks/new");

  await expect(page.getByRole("heading", { name: "创建行业研究任务" })).toBeVisible();
  await expect(page.getByRole("button", { name: "创建研究任务" })).toBeVisible();
  await expect(page.getByText("ChiefArchitect")).toBeVisible();
});
