import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("academy trial flow opens Chat", async ({ page }) => {
  await page.goto("/academy");
  const skip = page.getByRole("button", { name: "Skip" });
  if (await skip.isVisible().catch(() => false)) await skip.click();
  await expect(page.getByRole("heading", { name: /Academy/ })).toBeVisible();
  await expect(page.getByRole("button", { name: "Academy Guide" })).toBeVisible();
  await expect(page.getByRole("heading", { name: /Ask a first question|Hall of Verified Memory/ })).toBeVisible();
  await expect(page.getByTestId("tether-diorama")).toBeVisible();
  await page.getByRole("button", { name: "Start this trial" }).click();
  await expect(page).toHaveURL(/\/chat\/?/);
});
