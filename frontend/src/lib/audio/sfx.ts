/** Mirrors src/resileos/visual/sfx_map.py and audio_mix.py levels. */
export const SFX_TABLE = {
  hit: { effect: "impact_thud", db: -10, hz: 90, ms: 140 },
  whoosh: { effect: "air_whoosh", db: -12, hz: 420, ms: 220 },
  joke: { effect: "rimshot_tick", db: -14, hz: 880, ms: 90 },
  reveal: { effect: "shimmer_rise", db: -11, hz: 660, ms: 280 },
  cut: { effect: "splice_click", db: -16, hz: 1200, ms: 40 },
  fail: { effect: "dull_drop", db: -13, hz: 70, ms: 260 },
} as const;

export const MUSIC_DB = -20;
export const SFX_DB = -12;
export const VOICE_DB = -6;

export type SfxEvent = keyof typeof SFX_TABLE;

export function dbToGain(db: number): number {
  return 10 ** (db / 20);
}
