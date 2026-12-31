import type { LiveKind } from "@/components/spatial/LiveAppWindow";

export type MiniWindowSpec = {
  id: string;
  label: string;
  kind: LiveKind;
  href: string;
  x: number;
  y: number;
};

const extras: MiniWindowSpec[] = [];

export const CORE_WINDOWS: MiniWindowSpec[] = [
  { id: "app:chat", label: "Chat", kind: "chat", href: "/chat", x: -260, y: -40 },
  { id: "app:studio", label: "Studio", kind: "studio", href: "/studio", x: 40, y: -160 },
  { id: "app:academy", label: "Academy", kind: "academy", href: "/academy", x: 280, y: -40 },
  { id: "app:crawler", label: "Archive", kind: "crawler", href: "/crawler", x: 300, y: 120 },
  { id: "app:characters", label: "Characters", kind: "characters", href: "/characters", x: -280, y: 140 },
  { id: "app:guilds", label: "Guilds", kind: "guilds", href: "/academy/guilds", x: 160, y: 180 },
  { id: "app:hubs", label: "Hubs", kind: "hubs", href: "/hubs", x: -80, y: 200 },
  { id: "app:proof", label: "Receipts", kind: "proof", href: "/proof", x: -360, y: 40 },
  { id: "app:game", label: "Play", kind: "game", href: "/game", x: 80, y: 40 },
  { id: "app:video", label: "Video", kind: "video", href: "/video", x: 200, y: -180 },
  { id: "app:files", label: "Files", kind: "files", href: "/files", x: -180, y: -180 },
  { id: "app:research", label: "Research", kind: "research", href: "/characters", x: -40, y: -220 },
  { id: "app:social", label: "Shared learning", kind: "social", href: "/hubs", x: 360, y: 40 },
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
