export type VoiceRegister = "warm" | "technical" | "playful" | "neutral" | "low" | "plain";

export type VoiceRecipe = {
  recipe_id: string;
  soul_id: string;
  stt_engine: "whisper_stream" | "web_speech" | "typed";
  tts_voice: string;
  tts_rate: number;
  voice_register: VoiceRegister;
  prefers_voice: boolean;
  avg_response_len: number;
  keep_score: number;
  checkpoint_hash: string;
  language: string;
  captions_only: boolean;
};

const KEY = "resileos.voice.recipes";

export const KOKORO_VOICES = ["af_bella", "af_heart", "am_michael", "am_adam", "bf_emma"] as const;

export function defaultRecipe(soulId: string, voiceAnchor = "", rate = 1, register = "neutral"): VoiceRecipe {
  const mapped = mapVoiceAnchor(voiceAnchor, soulId);
  return {
    recipe_id: `voice:${soulId}`,
    soul_id: soulId,
    stt_engine: "web_speech",
    tts_voice: mapped,
    tts_rate: clampRate(rate),
    voice_register: (register as VoiceRegister) || "neutral",
    prefers_voice: true,
    avg_response_len: 40,
    keep_score: 0.5,
    checkpoint_hash: "",
    language: "en-US",
    captions_only: false,
  };
}

export function mapVoiceAnchor(anchor: string, soulId: string): string {
  const value = `${anchor} ${soulId}`.toLowerCase();
  if (value.includes("studio") || value.includes("michael")) return "am_michael";
  if (value.includes("play") || value.includes("heart")) return "af_heart";
  if (value.includes("emma")) return "bf_emma";
  if (value.includes("adam")) return "am_adam";
  return "af_bella";
}

export function clampRate(rate: number): number {
  return Math.max(0.8, Math.min(1.4, Number(rate) || 1));
}

export function loadRecipe(soulId: string, fallback?: Partial<VoiceRecipe>): VoiceRecipe {
  const base = defaultRecipe(soulId, fallback?.tts_voice, fallback?.tts_rate, fallback?.voice_register);
  if (typeof window === "undefined") return { ...base, ...fallback, soul_id: soulId };
  try {
    const all = JSON.parse(window.localStorage.getItem(KEY) || "{}") as Record<string, VoiceRecipe>;
    return { ...base, ...(all[soulId] || {}), ...fallback, soul_id: soulId };
  } catch {
    return base;
  }
}

export function saveRecipe(recipe: VoiceRecipe): void {
  if (typeof window === "undefined") return;
  try {
    const all = JSON.parse(window.localStorage.getItem(KEY) || "{}") as Record<string, VoiceRecipe>;
    all[recipe.soul_id] = recipe;
    window.localStorage.setItem(KEY, JSON.stringify(all));
  } catch {
    /* private mode */
  }
}

export type VoiceSignal =
  | "interrupt"
  | "say_again"
  | "silence"
  | "typed"
  | "spoke"
  | "too_formal"
  | "pick_voice";

export function learnFromSignal(recipe: VoiceRecipe, signal: VoiceSignal, voice?: string): VoiceRecipe {
  const next = { ...recipe };
  if (signal === "interrupt") next.tts_rate = clampRate(next.tts_rate - 0.05);
  if (signal === "say_again") next.tts_rate = clampRate(next.tts_rate - 0.05);
  if (signal === "silence") next.avg_response_len = Math.max(12, Math.round(next.avg_response_len * 0.9));
  if (signal === "typed") next.prefers_voice = false;
  if (signal === "spoke") next.prefers_voice = true;
  if (signal === "too_formal") next.voice_register = "playful";
  if (signal === "pick_voice" && voice) next.tts_voice = voice;
  next.keep_score = Math.min(1, next.keep_score + 0.02);
  return next;
}

export function shortenForRecipe(text: string, recipe: VoiceRecipe): string {
  const words = text.trim().split(/\s+/).filter(Boolean);
  if (words.length <= recipe.avg_response_len) return text.trim();
  return `${words.slice(0, recipe.avg_response_len).join(" ")}…`;
}
