import { expect, test } from "@playwright/test";

import { mockAppApis } from "../helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("L2 chat shows learning notes path", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByRole("heading", { name: "What do you want to know?" })).toBeVisible();
});

test("L2 characters vault page", async ({ page }) => {
  await page.goto("/characters");
  await expect(page.getByRole("heading", { name: "Characters" })).toBeVisible();
});

test("L2 academy lists a practice trial", async ({ page }) => {
  await page.goto("/academy");
  await expect(page.getByRole("heading", { name: "Chiron Academy" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Ask a first question" })).toBeVisible();
});

test("L2 crawler archive reader", async ({ page }) => {
  await page.goto("/crawler");
  await expect(page.getByRole("heading", { name: "Archive reader" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Fetch page" })).toBeVisible();
});

test("L2 guilds page", async ({ page }) => {
  await page.goto("/academy/guilds");
  await expect(page.locator("h1")).toBeVisible();
});

test("L2 commons feed", async ({ page }) => {
  await page.goto("/commons");
  await expect(page.locator("h1")).toBeVisible();
});

test("L2 hubs sharing controls", async ({ page }) => {
  await page.goto("/hubs");
  await expect(page.locator("h1")).toBeVisible();
});

test("L2 studio panels", async ({ page }) => {
  await page.goto("/studio");
  await expect(page.getByRole("heading", { name: "Studio" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Picture style and costumes" })).toBeVisible();
});

test("L2 cinema studio", async ({ page }) => {
  await page.goto("/studio/cinema");
  await expect(page.getByRole("heading", { name: "Cinema", exact: true })).toBeVisible();
});

test("L2 cinema dock sits in the studio tool dock", async ({ page }) => {
  await page.goto("/studio");
  await expect(page.getByRole("heading", { name: "Cinema tools" })).toBeVisible();
});

test("L2 docs home", async ({ page }) => {
  await page.goto("/docs");
  await expect(page.getByRole("heading", { name: "Resileos docs" })).toBeVisible();
});
