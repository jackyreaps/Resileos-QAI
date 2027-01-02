import { expect, test } from "@playwright/test";

import { mockAppApis } from "../helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("L3 talking portrait", async ({ page }) => {
  await page.goto("/souls/research_fact_audit");
  await expect(page.getByTestId("talking-portrait")).toBeVisible();
  await expect(page.getByTestId("soul-transcript")).toBeVisible();
});

test("L3 embodied soul host", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByTestId("embodied-soul-host")).toBeVisible();
});

test("L3 public soul profile", async ({ page }) => {
  await page.goto("/souls/research_fact_audit/profile");
  await expect(page.getByTestId("soul-profile")).toBeVisible();
  await expect(page.getByTestId("agent-depth")).toBeVisible();
});

test("L3 hire flow", async ({ page }) => {
  await page.goto("/souls/research_fact_audit/hire");
  await expect(page.getByTestId("soul-hire")).toBeVisible();
  await expect(page.getByTestId("hire-coming-soon")).toContainText("Coming soon");
});
