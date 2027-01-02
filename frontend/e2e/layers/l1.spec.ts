import { expect, test } from "@playwright/test";

import { mockAppApis } from "../helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("L1 hub shows live windows", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("spatial-canvas")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Chat" }).first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Cinema" }).first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Compute" }).first()).toBeVisible();
});

test("L1 zoom hud is present", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("navigation", { name: "Zoom level" })).toBeVisible();
});

test("L1 tool dock and command search", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByText("Tools for this room")).toBeVisible();
  await page.getByRole("button", { name: "Show" }).click();
  await expect(page.getByRole("link", { name: /Ask a question/ })).toBeVisible();
  await page.keyboard.press("Control+k");
  await expect(page.getByPlaceholder("Jump to an app, tool, or ask a question…")).toBeVisible();
});

test("L1 workspace chrome keeps recents", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByRole("button", { name: "Back" })).toBeVisible();
});
