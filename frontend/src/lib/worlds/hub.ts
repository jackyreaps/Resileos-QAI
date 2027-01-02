/** Mount points the PR #79 spatial hub can import. */

export { WorldsMiniWindow, WORLDS_COMMANDS, WORLDS_TOOL_DOCK } from "@/components/worlds/WorldsMiniWindow";
export { WorldPresenceLayer } from "@/components/worlds/WorldPresenceLayer";
export { WorldRuntimePanel } from "@/components/worlds/WorldRuntimePanel";

export const WORLDS_HUB_MOUNTS = [
  { id: "worlds.mini", exportName: "WorldsMiniWindow", slot: "mini-window" },
  { id: "worlds.presence", exportName: "WorldPresenceLayer", slot: "overlay" },
  { id: "worlds.runtime", exportName: "WorldRuntimePanel", slot: "tool-dock" },
  { id: "worlds.commands", exportName: "WORLDS_COMMANDS", slot: "cmdk" },
  { id: "worlds.dock", exportName: "WORLDS_TOOL_DOCK", slot: "tool-dock" },
] as const;
