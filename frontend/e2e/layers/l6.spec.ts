import { expect, test } from "@playwright/test";

import { mockAppApis } from "../helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("L6 learn this app starts a trial", async ({ page }) => {
  await page.goto("/chat?learn=/chat");
  await expect(page.getByRole("button", { name: /Start this trial|Resume this trial/ })).toBeVisible();
});

test("L6 tool dock names the trial", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByText("Tools for this room")).toBeVisible();
});
