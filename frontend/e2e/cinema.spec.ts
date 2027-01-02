import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("studio links to cinema and the tool dock exposes cinema controls", async ({ page }) => {
  await page.goto("/studio");
  const cinemaLink = page.getByRole("link", { name: "Open cinema timeline, queue, mix, and preview", exact: true }).first();
  await expect(cinemaLink).toBeVisible();
  await cinemaLink.click();
  await expect(page).toHaveURL(/\/studio\/cinema\/?/);
  await expect(page.getByRole("heading", { name: "Cinema", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Cinema tools" }).first()).toBeVisible();
});
