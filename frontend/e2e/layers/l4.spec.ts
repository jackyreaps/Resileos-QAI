import { expect, test } from "@playwright/test";

import { mockAppApis } from "../helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("L4 flip toggle", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("flip-toggle").first()).toBeVisible();
});

test("L4 hub presence controls", async ({ page }) => {
  await page.goto("/?quality=medium");
  await expect(page.getByTestId("living-hub")).toBeVisible();
});
