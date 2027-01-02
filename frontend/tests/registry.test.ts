import assert from "node:assert/strict";
import { test } from "node:test";

import { extraCommands, registerCommand } from "../src/lib/commands/registry";
import { listMiniWindows, registerMiniWindow } from "../src/lib/spatial/mini-windows";
import { allTools, registerTool } from "../src/lib/tools/registry";
import { costumeSharePayload, tierAllowed } from "../src/lib/visual-rig";

test("extension registries accept a packet plug-in", () => {
  const stopWindow = registerMiniWindow({
    id: "app:worldforge",
    label: "Worlds",
    kind: "world",
    href: "/game",
    x: 0,
    y: 80,
    packet: "worldforge",
  });
  const stopTool = registerTool({
    id: "worldforge-open",
    app: "game",
    name: "Open a world",
    blurb: "Plug-in from another packet.",
    href: "/game",
    status: "live",
  });
  const stopCommand = registerCommand({ id: "worldforge-cmd", group: "worlds", name: "WorldForge", href: "/game" });
  assert.equal(listMiniWindows().some((row) => row.id === "app:worldforge"), true);
  assert.equal(allTools().some((row) => row.id === "worldforge-open"), true);
  assert.equal(extraCommands().some((row) => row.id === "worldforge-cmd"), true);
  stopWindow();
  stopTool();
  stopCommand();
});

test("visual rig caps and costume packs stay share-safe", () => {
  assert.equal(tierAllowed("3d_high_fidelity", "2d_medallion"), false);
  assert.equal(tierAllowed("2d_articulated", "25d_physics"), true);
  const packed = costumeSharePayload({
    costume_id: "analyst_coat",
    character_anchor: "anchor:research_analyst",
    mesh_ref: "mesh:analyst_coat",
    label: "Analyst coat",
  });
  assert.equal(packed.includes("visual:costume"), true);
  assert.equal(packed.includes("secret"), false);
});
