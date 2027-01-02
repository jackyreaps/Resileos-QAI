import { api } from "@/lib/api";
import { defaultRecipe, type VoiceRecipe } from "@/lib/speech/voice-recipe";

export type SoulRecord = {
  soul_id: string;
  name: string;
  role_title?: string;
  character_anchor?: string;
  default_tier?: string;
  voice_anchor?: string;
  voice_rate?: number;
  voice_register?: string;
  unbound_obols?: string[];
  bound_obols?: string[];
  required_obols?: { slot_id: string; human_label: string }[];
  wardrobe?: Array<{ costume_id: string; label?: string; character_anchor: string; mesh_ref: string; palette?: string[] }>;
  equipped_costume?: string | null;
};

export type SoulTurn = {
  id: string;
  role: "user" | "soul";
  text: string;
  at: number;
  mode: "voice" | "text";
};

export const DEMO_SOULS: SoulRecord[] = [
  {
    soul_id: "research_fact_audit",
    name: "Research Guide",
    role_title: "Research & Fact-Audit Analyst",
    character_anchor: "anchor:research_analyst",
    voice_anchor: "af_bella",
    voice_rate: 1,
    voice_register: "technical",
    default_tier: "2d_medallion",
  },
  {
    soul_id: "3d_studio_director",
    name: "Studio Director",
    role_title: "3D Studio Director",
    character_anchor: "anchor:studio_director",
    voice_anchor: "am_michael",
    voice_rate: 0.95,
    voice_register: "low",
    default_tier: "2d_articulated",
  },
];

export async function listSouls(): Promise<{ souls: SoulRecord[]; live: boolean }> {
  try {
    const payload = await api<{ souls?: SoulRecord[] }>("/api/souls");
    const souls = payload.souls || [];
    if (souls.length) return { souls, live: true };
  } catch {
    /* backend may be offline in preview */
  }
  return { souls: DEMO_SOULS, live: false };
}

export async function getSoul(soulId: string): Promise<{ soul: SoulRecord; live: boolean }> {
  try {
    const soul = await api<SoulRecord>(`/api/souls/${encodeURIComponent(soulId)}`);
    if (soul?.soul_id) return { soul, live: true };
  } catch {
    /* fall through */
  }
  const demo = DEMO_SOULS.find((row) => row.soul_id === soulId) || {
    soul_id: soulId,
    name: soulId.replace(/[_-]/g, " "),
    role_title: "Soul",
    voice_anchor: "af_bella",
    voice_rate: 1,
    voice_register: "neutral",
  };
  return { soul: demo, live: false };
}

export function recipeFromSoul(soul: SoulRecord): VoiceRecipe {
  return defaultRecipe(soul.soul_id, soul.voice_anchor, soul.voice_rate, soul.voice_register);
}

const HISTORY_KEY = "resileos.soul.history";

export function loadHistory(soulId: string): SoulTurn[] {
  if (typeof window === "undefined") return [];
  try {
    const all = JSON.parse(window.localStorage.getItem(HISTORY_KEY) || "{}") as Record<string, SoulTurn[]>;
    return all[soulId] || [];
  } catch {
    return [];
  }
}

export function saveHistory(soulId: string, turns: SoulTurn[]): void {
  if (typeof window === "undefined") return;
  try {
    const all = JSON.parse(window.localStorage.getItem(HISTORY_KEY) || "{}") as Record<string, SoulTurn[]>;
    all[soulId] = turns.slice(-80);
    window.localStorage.setItem(HISTORY_KEY, JSON.stringify(all));
  } catch {
    /* private mode */
  }
}

export function appendHistory(soulId: string, turn: SoulTurn): SoulTurn[] {
  const next = [...loadHistory(soulId), turn];
  saveHistory(soulId, next);
  return next;
}
