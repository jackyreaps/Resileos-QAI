import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { mockAppApis } from "../helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("L7 quality query", async ({ page }) => {
  await page.goto("/?quality=low");
  await expect(page.locator("html")).toHaveAttribute("data-quality", "low");
});

test("L7 mobile home", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Resileos" })).toBeVisible();
});

test("L7 layers checklist is published", async ({ page }) => {
  const doc = readFileSync(join(process.cwd(), "../docs/frontend-layers.md"), "utf8");
  expect(doc).toContain("Frontend layers checklist");
  await page.goto("/everything");
  await expect(page.getByRole("heading", { name: "What you can do here" })).toBeVisible();
});

test("L7 codex", async ({ page }) => {
  await page.goto("/codex");
  await expect(page.getByRole("heading", { name: "Codex" })).toBeVisible();
});
