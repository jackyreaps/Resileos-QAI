import assert from "node:assert/strict";
import { test } from "node:test";

import { qualityBudget, readQualityParam } from "../src/lib/quality";
import { QUEST_CHAPTERS } from "../src/lib/progress/quests";
import { CODEX_SEED, codexProgress } from "../src/lib/progress/codex";
import { zoneForPath } from "../src/lib/audio/ambient";

test("quality query accepts low medium high and auto", () => {
  assert.equal(readQualityParam("?quality=low"), "low");
  assert.equal(readQualityParam("quality=high"), "high");
  assert.equal(readQualityParam("?quality=auto"), "auto");
  assert.equal(readQualityParam("?quality=ultra"), null);
});

test("low quality drops weather and shadows", () => {
  const low = qualityBudget("low");
  const high = qualityBudget("high");
  assert.equal(low.shadows, false);
  assert.equal(low.weather, 0);
  assert.ok(high.weather > low.weather);
  assert.ok(high.dpr > low.dpr);
});

test("quest chain has chapters choices and rewards", () => {
  assert.ok(QUEST_CHAPTERS.length >= 6);
  assert.ok(QUEST_CHAPTERS[0].choices && QUEST_CHAPTERS[0].choices.length >= 3);
  assert.ok(QUEST_CHAPTERS.every((row) => row.reward && row.href));
});

test("codex starts locked and counts progress", () => {
  const progress = codexProgress(CODEX_SEED);
  assert.equal(progress.unlocked, 0);
  assert.equal(progress.total, CODEX_SEED.length);
});

test("ambient zones follow the room", () => {
  assert.equal(zoneForPath("/academy"), "academy");
  assert.equal(zoneForPath("/commons"), "commons");
  assert.equal(zoneForPath("/game"), "play");
  assert.equal(zoneForPath("/"), "hub");
});
