import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("home shows the reliability dock and app cards", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Reliability" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Compute Shard dispatch, settlement, and pause state" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Guard Residual ABSTAIN and 15-minute anomalies" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Tuner Dream-cycle suggestions with human approval" })).toBeVisible();
});

test("compute, guard, and tuner pages load", async ({ page }) => {
  await page.goto("/compute");
  await expect(page.getByRole("heading", { name: "Compute shards" })).toBeVisible();
  await page.goto("/guard");
  await expect(page.getByRole("heading", { name: "Residual guard" })).toBeVisible();
  await page.goto("/tuner");
  await expect(page.getByRole("heading", { name: "Dream-cycle tuner" })).toBeVisible();
});
