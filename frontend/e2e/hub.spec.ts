import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("hub shows the 2D map and can flip toward 3D", async ({ page }) => {
  await page.goto("/?quality=low");
  await expect(page.getByTestId("extrude-stage")).toBeVisible();
  await expect(page.getByTestId("flip-toggle").first()).toBeVisible();
  await page.getByTestId("flip-toggle").first().click();
  await expect(page.getByTestId("flip-toggle").first()).toHaveText(/Flip to/);
});

test("codex and commons stay reachable", async ({ page }) => {
  await page.goto("/codex");
  await expect(page.getByRole("heading", { name: "Codex" })).toBeVisible();
  await page.goto("/commons");
  await expect(page.getByRole("heading", { name: /See what this hub is making|Commons/i })).toBeVisible();
});
