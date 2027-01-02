/** Tool-dock entries for Worlds. PR #79 spatial docks can mount these as-is. */

export type WorldsDockEntry = {
  id: string;
  label: string;
  href: string;
  description: string;
};

export const WORLDS_TOOL_DOCK: WorldsDockEntry[] = [
  { id: "worlds.enter", label: "Enter with My Soul", href: "/worlds", description: "Start a Styx-sandboxed session" },
  { id: "worlds.fork", label: "Fork & Remix", href: "/worlds", description: "Clone a public .rslz world" },
  { id: "worlds.publish", label: "Publish Across Styx", href: "/worlds?build=1", description: "Scrub and list a world" },
  { id: "worlds.assist", label: "Assist from a brief", href: "/worlds?build=1", description: "Compile locations and quests" },
  { id: "worlds.presence", label: "Live presence", href: "/worlds", description: "See who is in the world" },
  { id: "worlds.csg", label: "Dig, cut, combine", href: "/worlds", description: "Edit geometry as scene-graph ops" },
  { id: "worlds.coop", label: "Co-op quest", href: "/worlds", description: "Start a party quest in a live world" },
];
