import assert from "node:assert/strict";
import { test } from "node:test";

import { clipHint, EMPTY_OVERLAY, reduceOverlay } from "../src/lib/overlay/manager";
import { pinchDirection } from "../src/lib/spatial/gestures";
import { hrefForLevel, placeFromPath } from "../src/lib/spatial/routes";
import { clampScale } from "../src/lib/spatial/store";
import { learnFromSignal, defaultRecipe, shortenForRecipe } from "../src/lib/speech/voice-recipe";
import { mapVoiceAnchor } from "../src/lib/speech/voice-recipe";

test("scale stays between 0 and 5", () => {
  assert.equal(clampScale(-2), 0);
  assert.equal(clampScale(9), 5);
  assert.equal(clampScale(3.2), 3);
});

test("routes map to zoom levels", () => {
  assert.equal(placeFromPath("/").level, 0);
  assert.equal(placeFromPath("/projects").level, 1);
  assert.equal(placeFromPath("/souls").level, 2);
  assert.equal(placeFromPath("/souls/research_fact_audit").level, 3);
  assert.equal(placeFromPath("/souls/research_fact_audit/studio").level, 4);
  assert.equal(placeFromPath("/souls/research_fact_audit/game").level, 5);
});

test("zoom hrefs keep the active soul", () => {
  const place = placeFromPath("/souls/abc");
  assert.equal(hrefForLevel(3, place), "/souls/abc");
  assert.equal(hrefForLevel(5, place), "/souls/abc/game");
});

test("pinch direction uses a dead zone", () => {
  assert.equal(pinchDirection(100, 160), "in");
  assert.equal(pinchDirection(160, 100), "out");
  assert.equal(pinchDirection(100, 110), null);
});

test("hints stay at eight words", () => {
  assert.equal(clipHint("one two three four five six seven eight nine"), "one two three four five six seven eight");
});

test("conflict turns the eye red", () => {
  const next = reduceOverlay(EMPTY_OVERLAY, { type: "conflict", agentId: "a" });
  assert.equal(next.eye.red, true);
  assert.equal(next.eye.widen, true);
});

test("abstain also turns the eye red", () => {
  const next = reduceOverlay(EMPTY_OVERLAY, { type: "abstain", agentId: "a" });
  assert.equal(next.eye.red, true);
});

test("voice learning slows after interrupt", () => {
  const recipe = defaultRecipe("soul");
  const next = learnFromSignal(recipe, "interrupt");
  assert.ok(next.tts_rate < recipe.tts_rate);
});

test("studio souls map to a deeper voice", () => {
  assert.equal(mapVoiceAnchor("voice:studio_director", "studio"), "am_michael");
});

test("long replies shorten to the learned length", () => {
  const recipe = { ...defaultRecipe("soul"), avg_response_len: 3 };
  assert.equal(shortenForRecipe("one two three four five", recipe), "one two three…");
});
