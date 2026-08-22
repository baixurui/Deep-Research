import { expect, test } from "@playwright/test";

test("首页开始配置任务按钮进入创建任务页", async ({ page }) => {
  await page.goto("/");

  await page.getByRole("link", { name: "开始配置任务" }).click();

  await expect(page).toHaveURL(/\/research-tasks\/new$/);
  await expect(page.getByRole("heading", { name: "创建行业研究任务" })).toBeVisible();
});
