import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("hub exposes walk, emote, and shareable spot link", async ({ page }) => {
  await page.goto("/?quality=medium");
  const hub = page.getByTestId("living-hub");
  await expect(hub).toBeVisible();
  if (await page.getByRole("button", { name: "Walk the hub" }).isVisible().catch(() => false)) {
    await expect(page.getByTestId("hub-share-link")).toBeVisible();
    await page.getByRole("button", { name: "wave" }).click();
    await expect(page.getByText("You reacted: wave")).toBeVisible();
  } else {
    await expect(page.getByTestId("hub-presence-2d").or(page.getByLabel("All projects"))).toBeVisible();
  }
});
