import assert from "node:assert/strict";
import { test } from "node:test";

import { prefersFlatView } from "../src/lib/dimension";

test("dimension helpers exist for the 2D fallback", () => {
  assert.equal(typeof prefersFlatView, "function");
});
