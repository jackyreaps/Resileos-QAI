import assert from "node:assert/strict";
import { test } from "node:test";

import { GOLDEN_ANGLE, PHI, placeHubWindows, windowsOverlap } from "../src/lib/spatial/layout";

test("phi constants stay golden", () => {
  assert.ok(Math.abs(PHI - 1.6180339887) < 1e-6);
  assert.ok(GOLDEN_ANGLE > 2.3 && GOLDEN_ANGLE < 2.5);
});

test("hub windows do not overlap after phi placement", () => {
  const ids = Array.from({ length: 24 }, (_, index) => `app:${index}`);
  const placed = placeHubWindows(ids, { width: 900, height: 640 });
  for (let i = 0; i < placed.length; i += 1) {
    for (let j = i + 1; j < placed.length; j += 1) {
      assert.equal(windowsOverlap(placed[i], placed[j]), false, `${placed[i].id} overlaps ${placed[j].id}`);
    }
  }
});

test("resize keeps windows separated", () => {
  const ids = ["world:demo", "app:chat", "app:files", "app:social"];
  const placed = placeHubWindows(ids, { width: 480, height: 360 });
  assert.equal(windowsOverlap(placed[1], placed[2]), false);
});
