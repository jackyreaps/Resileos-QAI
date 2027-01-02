export type QualityPreset = "low" | "medium" | "high";

const KEY = "resileos.quality";

export function readQualityParam(search = ""): QualityPreset | "auto" | null {
  const value = new URLSearchParams(search.startsWith("?") ? search.slice(1) : search).get("quality");
  if (value === "low" || value === "medium" || value === "high" || value === "auto") return value;
  return null;
}

export function detectQuality(): QualityPreset {
  if (typeof window === "undefined") return "medium";
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const narrow = window.matchMedia("(max-width: 767px)").matches;
  const cores = navigator.hardwareConcurrency || 4;
  const memory = (navigator as Navigator & { deviceMemory?: number }).deviceMemory || 4;
  if (reduce || narrow || cores <= 4 || memory <= 4) return "low";
  if (cores >= 8 && memory >= 8) return "high";
  return "medium";
}

export function resolveQuality(search = typeof window === "undefined" ? "" : window.location.search): QualityPreset {
  const fromUrl = readQualityParam(search);
  if (fromUrl && fromUrl !== "auto") return fromUrl;
  try {
    const saved = window.localStorage.getItem(KEY);
    if (saved === "low" || saved === "medium" || saved === "high") return saved;
  } catch {
    /* private mode */
  }
  return detectQuality();
}

export function saveQuality(preset: QualityPreset): void {
  try {
    window.localStorage.setItem(KEY, preset);
  } catch {
    /* private mode */
  }
}

export function qualityBudget(preset: QualityPreset) {
  if (preset === "low") {
    return { dpr: 1, shadows: false, weather: 0, particles: 0, islands: true, physics: false, walk: false, sky: "flat" as const, htmlWindows: false };
  }
  if (preset === "high") {
    return { dpr: 1.75, shadows: true, weather: 180, particles: 80, islands: true, physics: true, walk: true, sky: "geospatial" as const, htmlWindows: true };
  }
  return { dpr: 1.25, shadows: false, weather: 60, particles: 24, islands: true, physics: true, walk: true, sky: "drei" as const, htmlWindows: true };
}
