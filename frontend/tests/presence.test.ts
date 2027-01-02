import assert from "node:assert/strict";
import { test } from "node:test";

import { canShowPresence, derivePresence, publicLabel } from "../src/lib/world/presence";
import { SFX_TABLE, dbToGain, MUSIC_DB } from "../src/lib/audio/sfx";
import { listWorldLayers, registerWorldLayer } from "../src/lib/world/worldforge";

test("anonymous sharing hides the real name", () => {
  assert.equal(publicLabel({ share_individual: "anonymous", display_alias: "Ash", soul_ref: "anchor:1", moniker_id: "m1" }, "Ash"), "Someone here");
  assert.equal(publicLabel({ share_individual: "alias", display_alias: "Ash", soul_ref: "anchor:1", moniker_id: "m1" }, "Ash"), "Ash");
});

test("private group sharing hides commons markers", () => {
  assert.equal(canShowPresence("private"), false);
  const markers = derivePresence({
    posts: [{ post_id: "p1", moniker: "Ash", asset_type: "visual", asset_ref: "a", diff: {}, caption: "amber", forked_from: null, timestamp: 1 }],
    moniker: {
      moniker_id: "m1",
      alias: "ash",
      display_alias: "Ash",
      soul_ref: "anchor:1",
      hub_id: "studio",
      soul_id: "s1",
      share_individual: "alias",
      share_group: "private",
      legion: null,
      tier_badge: "2d_medallion",
      crest_count: 0,
    },
  });
  assert.equal(markers.some((row) => row.kind === "commons"), false);
});

test("sfx map and music levels match the cinema mix", () => {
  assert.equal(SFX_TABLE.reveal.hz, 660);
  assert.ok(dbToGain(MUSIC_DB) < 0.2);
});

test("world forge layers can be registered without editing worlds here", () => {
  const stop = registerWorldLayer({ id: "layer:demo", label: "Demo", kind: "prop", x: 1, z: 2 });
  assert.equal(listWorldLayers().some((row) => row.id === "layer:demo"), true);
  stop();
});
