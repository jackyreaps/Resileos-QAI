import { expect, test } from "@playwright/test";

import { mockAppApis } from "../helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("L5 home showcase sections", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Fly through the living hub" })).toBeVisible();
});

test("L5 how it works", async ({ page }) => {
  await page.goto("/how-it-works");
  await expect(page.locator("h1")).toBeVisible();
});

test("L5 video room", async ({ page }) => {
  await page.goto("/video");
  await expect(page.getByRole("button", { name: "Export GIF" })).toBeVisible();
});

test("L5 play world", async ({ page }) => {
  await page.goto("/game");
  await expect(page.locator("h1")).toBeVisible();
});
