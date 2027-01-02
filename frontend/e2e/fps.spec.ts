import { expect, test } from "@playwright/test";

import { mockAppApis } from "./helpers";

test.beforeEach(async ({ page }) => {
  await mockAppApis(page);
});

test("hub frame rate stays usable", async ({ page }) => {
  await page.goto("/?quality=medium");
  await expect(page.getByRole("heading", { name: "Fly through the living hub" })).toBeVisible();
  const fps = await page.evaluate(async () => {
    const samples: number[] = [];
    let last = performance.now();
    await new Promise<void>((resolve) => {
      const tick = (now: number) => {
        samples.push(1000 / Math.max(1, now - last));
        last = now;
        if (samples.length >= 45) resolve();
        else requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
    const mid = samples.slice(8);
    return mid.reduce((sum, value) => sum + value, 0) / mid.length;
  });
  expect(fps).toBeGreaterThan(20);
  test.info().annotations.push({ type: "fps", description: fps.toFixed(1) });
});
