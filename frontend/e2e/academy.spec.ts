import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("academy trial flow opens Chat", async ({ page }) => {
  await page.goto("/academy");
  await expect(page.getByRole("heading", { name: "Chiron Academy" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Academy Guide" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Ask a first question" })).toBeVisible();
  await page.getByRole("button", { name: "Start this trial" }).click();
  await expect(page).toHaveURL(/\/chat\/?/);
});
