import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("chat answers a sample question", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByRole("heading", { name: "What do you want to know?" })).toBeVisible();
  await page.getByPlaceholder("Ask a question, paste a website, or drop in notes").fill("Where is the company Alice works at located?");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("Acme is in Paris.").first()).toBeVisible();
});

test("chat search recalls a saved fact", async ({ page }) => {
  await page.goto("/chat");
  await expect(page.getByRole("heading", { name: "What do you want to know?" })).toBeVisible();
  await page.keyboard.press("Control+k");
  const recall = page.getByPlaceholder("Find a saved fact");
  if (!(await recall.isVisible().catch(() => false))) {
    await page.goto("/chat?recall=1");
  }
  await expect(page.getByPlaceholder("Find a saved fact")).toBeVisible();
  await page.getByPlaceholder("Find a saved fact").fill("alice");
  await expect(page.getByRole("button", { name: /alice/i })).toBeVisible();
});
