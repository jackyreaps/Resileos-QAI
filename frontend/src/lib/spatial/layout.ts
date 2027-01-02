/** Golden-ratio hub placement. Phi ranking only: earlier windows sit nearer the center. */

export const PHI = (1 + Math.sqrt(5)) / 2;
export const GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5));

export type PlacedWindow = { id: string; x: number; y: number };

export type LayoutBox = {
  width: number;
  height: number;
};

const DEFAULT_WINDOW = { width: 236, height: 196 };
const GAP = 18;

export function placeHubWindows(
  ids: string[],
  viewport: LayoutBox = { width: 1040, height: 720 },
  windowSize: LayoutBox = DEFAULT_WINDOW,
): PlacedWindow[] {
  const span = Math.max(viewport.width, 640);
  const radiusStep = Math.max(windowSize.width, windowSize.height) * 0.78 * (span / 1040);
  const placed: PlacedWindow[] = ids.map((id, index) => {
    if (index === 0) return { id, x: 0, y: 0 };
    const radius = radiusStep * Math.sqrt(index);
    const angle = index * GOLDEN_ANGLE;
    return { id, x: Math.cos(angle) * radius, y: Math.sin(angle) * radius };
  });
  separateWindows(placed, windowSize);
  return placed;
}

export function separateWindows(placed: PlacedWindow[], windowSize: LayoutBox = DEFAULT_WINDOW): void {
  const minX = windowSize.width + GAP;
  const minY = windowSize.height + GAP;
  for (let pass = 0; pass < 32; pass += 1) {
    let moved = false;
    for (let i = 0; i < placed.length; i += 1) {
      for (let j = i + 1; j < placed.length; j += 1) {
        const a = placed[i];
        const b = placed[j];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const overlapX = minX - Math.abs(dx);
        const overlapY = minY - Math.abs(dy);
        if (overlapX <= 0 || overlapY <= 0) continue;
        moved = true;
        if (overlapX < overlapY) {
          const push = overlapX / 2 + 0.5;
          const dir = dx === 0 ? (i % 2 === 0 ? -1 : 1) : Math.sign(dx);
          a.x -= push * dir;
          b.x += push * dir;
        } else {
          const push = overlapY / 2 + 0.5;
          const dir = dy === 0 ? (j % 2 === 0 ? -1 : 1) : Math.sign(dy);
          a.y -= push * dir;
          b.y += push * dir;
        }
      }
    }
    if (!moved) break;
  }
}

export function windowsOverlap(
  a: PlacedWindow,
  b: PlacedWindow,
  windowSize: LayoutBox = DEFAULT_WINDOW,
): boolean {
  return Math.abs(a.x - b.x) < windowSize.width + GAP && Math.abs(a.y - b.y) < windowSize.height + GAP;
}
