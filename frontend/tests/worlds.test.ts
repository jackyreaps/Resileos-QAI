import assert from "node:assert/strict";
import { test } from "node:test";

import { WORLDS_COMMANDS } from "../src/lib/worlds/commands";
import { WORLDS_TOOL_DOCK } from "../src/lib/worlds/dock";
import { WORLDS_HUB_MOUNTS } from "../src/lib/worlds/hub";
import { GENRE_LABELS, emptyDraft, integrityLabel, integrityPct } from "../src/lib/worlds";

test("world forge genres and integrity labels stay readable", () => {
  assert.equal(GENRE_LABELS.mystery_investigation, "Mystery Investigation");
  assert.equal(integrityPct(0.876), "88%");
  assert.equal(
    integrityLabel({
      target_id: "w",
      target_type: "world_shard",
      verified_quest_clears: 0,
      active_visiting_souls: 0,
      fork_remix_count: 0,
      structural_integrity_score: 0,
      popularity_rank_score: 0,
    }),
    "No visits yet",
  );
  assert.equal(emptyDraft("mira").creator_id, "mira");
});

test("PR 79 plug-in exports include lobby, builder, and dock actions", () => {
  assert.ok(WORLDS_COMMANDS.some((item) => item.href === "/worlds"));
  assert.ok(WORLDS_COMMANDS.some((item) => item.id === "worlds.build"));
  assert.ok(WORLDS_TOOL_DOCK.some((item) => item.id === "worlds.enter"));
  assert.ok(WORLDS_TOOL_DOCK.some((item) => item.id === "worlds.fork"));
  assert.ok(WORLDS_HUB_MOUNTS.some((item) => item.id === "worlds.presence"));
  assert.ok(WORLDS_TOOL_DOCK.some((item) => item.id === "worlds.csg"));
  assert.ok(WORLDS_TOOL_DOCK.some((item) => item.id === "worlds.coop"));
});
