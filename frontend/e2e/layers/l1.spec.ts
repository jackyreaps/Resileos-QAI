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

test("L1 every live window can expand", async ({ page }) => {
  test.setTimeout(180_000);
  await page.addInitScript(() => {
    window.localStorage.removeItem("resileos.spatial.camera");
    window.sessionStorage.setItem("resileos.coach.skip", "1");
    window.localStorage.setItem("resileos.intro.done", "1");
  });
  await page.goto("/");
  const canvas = page.getByTestId("spatial-canvas");
  await expect(canvas).toBeVisible();
  await canvas.scrollIntoViewIfNeeded();
  await expect(page.getByTestId("hub-window-app:chat")).toBeVisible();
  const ids = await canvas.locator("[data-window]").evaluateAll((nodes) =>
    nodes.map((node) => node.getAttribute("data-window") || "").filter(Boolean),
  );
  expect(ids.length).toBeGreaterThan(8);
  for (const id of ids) {
    await page.evaluate((windowId) => {
      const win = document.querySelector(`[data-testid="hub-window-${windowId}"]`);
      const button = [...(win?.querySelectorAll("button") || [])].find((node) => node.textContent?.trim() === "Expand");
      button?.click();
    }, id);
    await expect(page.getByTestId(`hub-window-${id}`)).toHaveAttribute("data-expanded", "true");
    await expect(page.getByTestId("expanded-window")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("expanded-window")).toHaveCount(0);
  }
});
