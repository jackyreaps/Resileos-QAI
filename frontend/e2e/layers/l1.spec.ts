import { expect, test } from "@playwright/test";

import { mockAppApis } from "../helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("L1 hub shows live windows", async ({ page }) => {
  await page.goto("/?quality=low");
  await expect(page.getByTestId("extrude-stage")).toBeVisible();
});

test("L1 living hub heading is present", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Fly through the living hub" })).toBeVisible();
});

test("L1 zoom hud is present", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("navigation", { name: "Zoom level" })).toBeVisible();
});

test("L1 tool dock and command search", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByText("Tools for this room")).toBeVisible();
  await page.keyboard.press("Control+k");
  await expect(page.getByPlaceholder("Jump to an app, tool, or ask a question…")).toBeVisible();
});

test("L1 workspace chrome keeps recents", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByRole("button", { name: "Back" })).toBeVisible();
});
