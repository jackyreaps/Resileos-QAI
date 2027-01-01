import { expect, test } from "@playwright/test";

test("docs home is public and searchable", async ({ page }) => {
  await page.goto("/docs");
  await expect(page.getByRole("heading", { name: "Resileos docs" })).toBeVisible();
  await page.getByRole("link", { name: "Open Chat" }).first().click();
  await expect(page).toHaveURL(/\/chat\/?/);
});

test("docs search finds the Chat guide", async ({ page }) => {
  await page.goto("/docs");
  await expect(page.getByRole("heading", { name: "Resileos docs" })).toBeVisible();
  const searchTrigger = page.getByRole("button", { name: /Search/i }).first();
  await expect(searchTrigger).toBeVisible();
  await searchTrigger.click();
  const search = page.getByRole("combobox", { name: /Search/i });
  await expect(search).toBeVisible();
  await search.fill("saved facts");
  await expect(page.getByRole("option", { name: /Chat/i }).first()).toBeVisible();
});
