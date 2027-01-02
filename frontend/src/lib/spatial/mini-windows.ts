import type { LiveKind } from "@/components/spatial/LiveAppWindow";

export type MiniWindowSpec = {
  id: string;
  label: string;
  kind: LiveKind;
  href: string;
  x: number;
  y: number;
  packet: string;
};

const extras: MiniWindowSpec[] = [];

/** Packet order: Genesis, vault/research, Chiron, guilds, social share, world/cinema, then later main work. */
export const CORE_WINDOWS: MiniWindowSpec[] = [
  { id: "app:chat", label: "Chat", kind: "chat", href: "/chat", x: -260, y: -40, packet: "genesis" },
  { id: "app:proof", label: "Receipts", kind: "proof", href: "/proof", x: -360, y: 40, packet: "genesis" },
  { id: "app:hubs", label: "Hubs", kind: "hubs", href: "/hubs", x: -80, y: 200, packet: "genesis" },
  { id: "app:files", label: "Files", kind: "files", href: "/files", x: -180, y: -180, packet: "genesis" },
  { id: "app:characters", label: "Characters", kind: "characters", href: "/characters", x: -280, y: 140, packet: "vault" },
  { id: "app:research", label: "Research", kind: "research", href: "/characters", x: -40, y: -220, packet: "vault" },
  { id: "app:academy", label: "Academy", kind: "academy", href: "/academy", x: 280, y: -40, packet: "chiron" },
  { id: "app:crawler", label: "Archive", kind: "crawler", href: "/crawler", x: 300, y: 120, packet: "chiron" },
  { id: "app:guilds", label: "Guilds", kind: "guilds", href: "/academy/guilds", x: 160, y: 180, packet: "guilds" },
  { id: "app:social", label: "Shared learning", kind: "social", href: "/commons", x: 360, y: 40, packet: "social" },
  { id: "app:studio", label: "Studio", kind: "studio", href: "/studio", x: 40, y: -160, packet: "world" },
  { id: "app:cinema", label: "Cinema", kind: "cinema", href: "/studio/cinema", x: 120, y: -240, packet: "world" },
  { id: "app:video", label: "Video", kind: "video", href: "/video", x: 200, y: -180, packet: "world" },
  { id: "app:game", label: "Play", kind: "game", href: "/game", x: 80, y: 40, packet: "world" },
  { id: "app:worlds", label: "World Forge", kind: "world", href: "/worlds", x: 240, y: 80, packet: "worlds" },
  { id: "app:commons", label: "Commons", kind: "social", href: "/commons", x: 400, y: 140, packet: "social" },
  { id: "app:docs", label: "Docs", kind: "docs", href: "/docs", x: -400, y: 80, packet: "docs" },
  { id: "app:compute", label: "Compute", kind: "compute", href: "/compute", x: -40, y: 260, packet: "reliability" },
  { id: "app:guard", label: "Guard", kind: "guard", href: "/guard", x: 80, y: 280, packet: "reliability" },
  { id: "app:tuner", label: "Tuner", kind: "tuner", href: "/tuner", x: 200, y: 260, packet: "reliability" },
  { id: "app:improve", label: "Improvements", kind: "improve", href: "/improve", x: -320, y: -160, packet: "improve" },
];

/** Other packets register a live mini-window here. */
export function registerMiniWindow(spec: MiniWindowSpec): () => void {
  extras.push(spec);
  return () => {
    const index = extras.findIndex((row) => row.id === spec.id);
    if (index >= 0) extras.splice(index, 1);
  };
}

export function listMiniWindows(): MiniWindowSpec[] {
  return [...CORE_WINDOWS, ...extras];
}
