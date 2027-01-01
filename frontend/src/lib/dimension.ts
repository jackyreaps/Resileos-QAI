export type ViewDimension = "2d" | "3d";

const KEY = "resileos.dimension";

export function prefersFlatView(): boolean {
  if (typeof window === "undefined") return true;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const narrow = window.matchMedia("(max-width: 767px)").matches;
  const quality = document.documentElement.dataset.quality;
  return reduce || narrow || quality === "low";
}

export function readDimension(): ViewDimension {
  if (typeof window === "undefined") return "2d";
  if (prefersFlatView()) return "2d";
  try {
    const saved = window.localStorage.getItem(KEY);
    if (saved === "2d" || saved === "3d") return saved;
  } catch {
    /* private mode */
  }
  return "3d";
}

export function writeDimension(next: ViewDimension): ViewDimension {
  try {
    window.localStorage.setItem(KEY, next);
  } catch {
    /* private mode */
  }
  window.dispatchEvent(new CustomEvent("resileos:dimension", { detail: next }));
  return next;
}

export function flipDimension(): ViewDimension {
  return writeDimension(readDimension() === "3d" ? "2d" : "3d");
}
