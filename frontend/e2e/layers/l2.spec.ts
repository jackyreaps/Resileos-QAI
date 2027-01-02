import { expect, test } from "@playwright/test";

import { mockAppApis } from "../helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("L2 chat shows learning notes path", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByRole("heading", { name: "What do you want to know?" })).toBeVisible();
  await expect(page.getByText("Hub Updates · Dream Evolution")).toBeVisible();
  await expect(page.getByText("Shorter answers after practice")).toBeVisible();
  await page.getByRole("button", { name: "Run Dream Pass" }).click();
});

test("L2 characters vault page", async ({ page }) => {
  await page.goto("/characters");
  await expect(page.getByRole("heading", { name: "Characters" })).toBeVisible();
  await expect(page.getByText("Credentials stay in the vault")).toBeVisible();
  await page.getByRole("button", { name: "Add research analyst" }).click();
});

test("L2 academy lists a practice trial", async ({ page }) => {
  await page.goto("/academy");
  await expect(page.getByRole("heading", { name: "Chiron Academy" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Ask a first question" })).toBeVisible();
  await expect(page.getByText("Render tier 2d_articulated")).toBeVisible();
  await page.getByRole("button", { name: "Start this trial" }).click();
  await expect(page).toHaveURL(/\/chat/, { timeout: 15_000 });
});

test("L2 crawler archive reader", async ({ page }) => {
  await page.goto("/crawler");
  await expect(page.getByRole("heading", { name: "Archive reader" })).toBeVisible();
  await page.getByLabel("Public URL").fill("https://example.com");
  await expect(page.getByRole("button", { name: "Fetch page" })).toBeEnabled();
});

test("L2 guilds page", async ({ page }) => {
  await page.goto("/academy/guilds");
  await expect(page.getByRole("heading", { name: "Guilds & Sectors" })).toBeVisible();
  await expect(page.getByText("Guild Master Crest")).toBeVisible();
});

test("L2 commons feed", async ({ page }) => {
  await page.goto("/commons");
  await expect(page.getByRole("heading", { name: "See what this hub is making" })).toBeVisible();
  await expect(page.getByText("Harbor dusk look")).toBeVisible();
  await page.getByRole("button", { name: "Remix this" }).click();
  await page.getByRole("link", { name: "See shared starting points" }).click();
  await expect(page).toHaveURL(/\/commons\/consensus/);
});

test("L2 hubs sharing controls", async ({ page }) => {
  await page.goto("/hubs");
  await expect(page.getByRole("heading", { name: "Hubs & Templates" })).toBeVisible();
  await page.getByRole("button", { name: "Anonymous" }).click();
  await page.getByRole("button", { name: "Private" }).click();
  await expect(page.getByRole("button", { name: /Sharing saved/ })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("button", { name: "Anonymous" })).toHaveClass(/bg-primary/);
  await expect(page.getByRole("button", { name: "Private" })).toHaveClass(/bg-primary/);
});

test("L2 studio panels", async ({ page }) => {
  await page.goto("/studio");
  await expect(page.getByRole("heading", { name: "Studio" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Picture style and costumes" })).toBeVisible();
  await page.getByRole("link", { name: "Open cinema timeline, queue, mix, and preview" }).click();
  await expect(page).toHaveURL(/\/studio\/cinema\/?/, { timeout: 15_000 });
  await expect(page.getByRole("heading", { name: "Cinema", exact: true })).toBeVisible({ timeout: 15_000 });
});

test("L2 cinema studio", async ({ page }) => {
  await page.goto("/studio/cinema");
  await expect(page.getByRole("heading", { name: "Cinema", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Cinema tools" })).toBeVisible();
});

test("L2 cinema dock sits in the studio tool dock", async ({ page }) => {
  await page.goto("/studio");
  await expect(page.getByRole("heading", { name: "Cinema tools" })).toBeVisible();
  await page.getByRole("button", { name: "Show" }).first().click();
});

test("L2 docs home", async ({ page }) => {
  await page.goto("/docs");
  await expect(page.getByRole("heading", { name: "Resileos docs" })).toBeVisible();
  await expect(page.getByRole("link", { name: /Chat|API|guide/i }).first()).toBeVisible();
});

test("L2 hub mounts World Forge exports", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("worlds-hub-mount")).toBeVisible();
  await expect(page.getByTestId("worlds-hub-mount").getByRole("heading", { name: "World Forge" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Browse sample hubs" })).toBeVisible();
  await page.keyboard.press("Control+k");
  await expect(page.getByRole("option", { name: "Open World Forge" })).toBeVisible();
});

test("L2 worlds lobby stays reachable", async ({ page }) => {
  await page.goto("/worlds");
  await expect(page.getByRole("heading", { name: "World Forge & Social" })).toBeVisible();
  await page.goto("/worlds/play?id=world-demo");
  await expect(page.getByRole("heading", { name: "Harbor Mystery" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Back to lobby" })).toBeVisible();
});
