import { expect, test } from "@playwright/test";

test("创建任务页展示标题、固定字段顺序和提交按钮", async ({ page }) => {
  await page.goto("/research-tasks/new");

  await expect(page.getByRole("heading", { name: "创建行业研究任务" })).toBeVisible();
  await expect(page.getByRole("button", { name: "创建研究任务" })).toBeVisible();
  await expect(page.getByText("创建任务 -> 初始化工作区 -> 生成研究计划 -> 用户确认")).toBeVisible();
  await expect(page.getByText("报告模板", { exact: true })).toBeVisible();
  await expect(page.getByText("行业进入研究", { exact: true })).toBeVisible();
  await expect(page.getByText("竞品扫描", { exact: true })).toBeVisible();
  await expect(page.getByText("政策影响分析", { exact: true })).toBeVisible();

  const labels = ["报告模板", "行业名称", "研究地区", "时间范围", "研究目的", "目标读者", "排除范围"];
  const labelPositions = await Promise.all(
    labels.map(async (label) => {
      const box = await page.getByText(label, { exact: true }).boundingBox();
      expect(box, `${label} should be visible`).not.toBeNull();
      return box!.y * 10000 + box!.x;
    })
  );

  expect(labelPositions).toEqual([...labelPositions].sort((firstPosition, secondPosition) => firstPosition - secondPosition));
});
