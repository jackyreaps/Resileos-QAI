import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("pricing checkout stays a preview when Stripe is unset", async ({ page }) => {
  await page.goto("/pricing");
  await expect(page.getByRole("heading", { name: "Pricing" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Plus" })).toBeVisible();
  await page.getByRole("button", { name: "Checkout with Stripe" }).first().click();
  await expect(page.getByText(/not configured in this preview/i)).toBeVisible();
});
