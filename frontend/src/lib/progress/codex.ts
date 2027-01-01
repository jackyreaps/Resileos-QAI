export type CodexKind = "skill" | "costume" | "world" | "receipt" | "place";

export type CodexEntry = {
  id: string;
  kind: CodexKind;
  title: string;
  detail: string;
  unlocked: boolean;
};

const KEY = "resileos.codex";

export const CODEX_SEED: CodexEntry[] = [
  { id: "place:hub", kind: "place", title: "Living hub", detail: "Fly between rooms in the spatial world.", unlocked: false },
  { id: "place:chat", kind: "place", title: "Chat", detail: "Ask, save, and search the web on a miss.", unlocked: false },
  { id: "place:souls", kind: "place", title: "Souls", detail: "Talk with a character that remembers.", unlocked: false },
  { id: "place:academy", kind: "place", title: "Academy", detail: "Practice trials that stay saved.", unlocked: false },
  { id: "place:studio", kind: "place", title: "Studio", detail: "Picture layers, rigs, and costume packs.", unlocked: false },
  { id: "place:commons", kind: "place", title: "Commons", detail: "Share a short look and remix one.", unlocked: false },
  { id: "place:guilds", kind: "place", title: "Guilds", detail: "Mastery tracks and shared kits.", unlocked: false },
  { id: "skill:talk", kind: "skill", title: "Talk with a Soul", detail: "Open a Soul and keep the conversation.", unlocked: false },
  { id: "skill:trial", kind: "skill", title: "Finish a trial step", detail: "Academy progress stays on this device and the Soul.", unlocked: false },
  { id: "costume:pack", kind: "costume", title: "Costume pack", detail: "A Styx-safe look you can share.", unlocked: false },
  { id: "world:play", kind: "world", title: "Play world", detail: "Walk the small world.", unlocked: false },
  { id: "receipt:check", kind: "receipt", title: "Checked receipt", detail: "Verify a shared proof when you need to trust an answer.", unlocked: false },
];

export function readCodex(): CodexEntry[] {
  if (typeof window === "undefined") return CODEX_SEED;
  try {
    const saved = JSON.parse(window.localStorage.getItem(KEY) || "null") as CodexEntry[] | null;
    if (!saved?.length) return CODEX_SEED;
    const byId = new Map(saved.map((row) => [row.id, row]));
    return CODEX_SEED.map((row) => ({ ...row, unlocked: Boolean(byId.get(row.id)?.unlocked) }));
  } catch {
    return CODEX_SEED;
  }
}

export function unlockCodex(id: string): CodexEntry[] {
  const next = readCodex().map((row) => (row.id === id ? { ...row, unlocked: true } : row));
  try {
    window.localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    /* private mode */
  }
  return next;
}

export function unlockCodexForPath(path: string): CodexEntry[] {
  const clean = path.split("?")[0] || "/";
  if (clean === "/") return unlockCodex("place:hub");
  if (clean.startsWith("/chat")) return unlockCodex("place:chat");
  if (clean.startsWith("/souls")) {
    unlockCodex("skill:talk");
    return unlockCodex("place:souls");
  }
  if (clean.startsWith("/academy/guilds")) return unlockCodex("place:guilds");
  if (clean.startsWith("/academy")) return unlockCodex("place:academy");
  if (clean.startsWith("/studio")) return unlockCodex("place:studio");
  if (clean.startsWith("/commons")) return unlockCodex("place:commons");
  if (clean.startsWith("/game")) return unlockCodex("world:play");
  if (clean.startsWith("/proof")) return unlockCodex("receipt:check");
  return readCodex();
}

export function codexProgress(entries = readCodex()): { unlocked: number; total: number } {
  return { unlocked: entries.filter((row) => row.unlocked).length, total: entries.length };
}
