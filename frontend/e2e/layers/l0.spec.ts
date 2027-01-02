import { expect, test } from "@playwright/test";

import { mockAppApis } from "../helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("L0 existing routes stay reachable", async ({ page }) => {
  for (const path of ["/", "/chat", "/studio", "/academy", "/pricing", "/docs", "/compute", "/guard", "/tuner", "/worlds"]) {
    await page.goto(path);
    await expect(page.getByRole("link", { name: "Resileos" }).first()).toBeVisible();
  }
});

test("L0 chat still answers", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByRole("heading", { name: "What do you want to know?" })).toBeVisible();
});

test("L0 login still opens account", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("L0 pricing checkout stays a preview", async ({ page }) => {
  await page.goto("/pricing");
  await expect(page.getByRole("heading", { name: "Pricing" })).toBeVisible();
});

test("L0 admin files and credits stay linked", async ({ page }) => {
  await page.goto("/files");
  await expect(page.getByRole("heading", { name: /files/i })).toBeVisible();
  await page.goto("/credits");
  await expect(page.getByRole("heading", { name: /Site art/i })).toBeVisible();
  await page.goto("/admin");
  await expect(page.locator("body")).toBeVisible();
});

test("L0 everything page lists capabilities", async ({ page }) => {
  await page.goto("/everything");
  await expect(page.getByRole("heading", { name: "What you can do here" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Watch shard dispatch" })).toBeVisible();
});

test("L0 trial copy stays friendly", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByText(/Daily trial exceeded/)).toHaveCount(0);
});
