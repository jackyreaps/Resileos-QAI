import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("studio shows rearrangeable sample panels", async ({ page }) => {
  await page.goto("/studio");
  await expect(page.getByRole("heading", { name: "Studio" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Hub graph" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Saved facts" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "World frames" })).toBeVisible();
  await expect(page.getByText("alice").first()).toBeVisible({ timeout: 15000 });
});
