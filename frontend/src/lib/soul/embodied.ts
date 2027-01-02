import type { MedallionState } from "@/components/souls/MedallionAvatar";

export type SoulMood = MedallionState | "confident" | "unsure";
export type Viseme = "rest" | "aa" | "oh" | "ee" | "mm" | "fv";

export type EmbodiedState = {
  soulId: string;
  name: string;
  mood: SoulMood;
  caption: string;
  viseme: Viseme;
  loudness: number;
  gaze: { x: number; y: number };
  lookAt: string;
  walkingTo: string;
  captionsOnly: boolean;
  handsFree: boolean;
};

const KEY = "resileos.active.soul";
const listeners = new Set<(state: EmbodiedState) => void>();

let state: EmbodiedState = {
  soulId: "research_fact_audit",
  name: "Research Guide",
  mood: "idle",
  caption: "Tap to talk",
  viseme: "rest",
  loudness: 0,
  gaze: { x: 0, y: 0 },
  lookAt: "",
  walkingTo: "",
  captionsOnly: false,
  handsFree: false,
};

export function readActiveSoul(): string {
  if (typeof window === "undefined") return state.soulId;
  try {
    return window.localStorage.getItem(KEY) || state.soulId;
  } catch {
    return state.soulId;
  }
}

export function writeActiveSoul(soulId: string, name?: string): void {
  try {
    window.localStorage.setItem(KEY, soulId);
  } catch {
    /* private mode */
  }
  patchEmbodied({ soulId, name: name || state.name });
}

export function readEmbodied(): EmbodiedState {
  return state;
}

export function patchEmbodied(next: Partial<EmbodiedState>): EmbodiedState {
  state = { ...state, ...next };
  listeners.forEach((listener) => listener(state));
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("resileos:soul", { detail: state }));
  }
  return state;
}

export function subscribeEmbodied(listener: (state: EmbodiedState) => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function visemeFromSpeech(text: string, loudness: number, at = Date.now()): Viseme {
  if (loudness < 0.04) return "rest";
  const clean = text.toLowerCase().replace(/[^a-z]/g, "");
  if (!clean) return loudness > 0.2 ? "aa" : "mm";
  const letter = clean[Math.floor(at / 90) % clean.length] || "a";
  if ("mbp".includes(letter)) return "mm";
  if ("fv".includes(letter)) return "fv";
  if ("eiy".includes(letter)) return "ee";
  if ("ouw".includes(letter)) return "oh";
  return "aa";
}

export function mouthOpen(viseme: Viseme, loudness: number): number {
  if (viseme === "rest" || viseme === "mm") return 0.04 + loudness * 0.08;
  if (viseme === "ee") return 0.12 + loudness * 0.18;
  if (viseme === "oh") return 0.2 + loudness * 0.28;
  if (viseme === "fv") return 0.1 + loudness * 0.16;
  return 0.18 + loudness * 0.42;
}
