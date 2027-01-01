import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("home loads and can open Chat", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Resileos" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  const spatial = page.getByRole("heading", { name: "All projects" });
  if (await spatial.isVisible().catch(() => false)) {
    await expect(page.getByLabel("All projects")).toBeVisible();
  } else {
    await expect(page.getByRole("heading", { name: "Resileos Apps" })).toBeVisible();
  }

  await page.getByRole("link", { name: "Open Chat" }).click();
  await expect(page).toHaveURL(/\/chat\/?/);
  await expect(page.getByRole("heading", { name: "What do you want to know?" })).toBeVisible();
});
