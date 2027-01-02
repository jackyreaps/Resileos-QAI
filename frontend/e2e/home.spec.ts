import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("home loads and can open Chat", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Resileos" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Fly through the living hub" })).toBeVisible();
  await page.goto("/chat");
  await expect(page).toHaveURL(/\/chat\/?/);
  await expect(page.getByRole("heading", { name: "What do you want to know?" })).toBeVisible();
});
