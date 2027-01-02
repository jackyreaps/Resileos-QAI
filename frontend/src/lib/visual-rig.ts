export const RENDER_TIERS = [
  { id: "2d_medallion", label: "Portrait", blurb: "A still medallion.", cost: 1 },
  { id: "2d_articulated", label: "Moving 2D", blurb: "A simple moving figure.", cost: 1 },
  { id: "25d_physics", label: "Layered 2.5D", blurb: "Depth and light motion.", cost: 3 },
  { id: "3d_high_fidelity", label: "Full 3D", blurb: "The richest paint target.", cost: 5 },
] as const;

export type RenderTierId = (typeof RENDER_TIERS)[number]["id"];

export const TIER_ORDER = RENDER_TIERS.map((row) => row.id);

export function tierAllowed(wanted: string, cap: string): boolean {
  const a = TIER_ORDER.indexOf(wanted as RenderTierId);
  const b = TIER_ORDER.indexOf(cap as RenderTierId);
  if (a < 0 || b < 0) return wanted === "2d_medallion";
  return a <= b;
}

export type CostumePack = {
  costume_id: string;
  character_anchor: string;
  mesh_ref: string;
  palette?: string[];
  style_weights?: string;
  label?: string;
};

export function costumeSharePayload(pack: CostumePack): string {
  return JSON.stringify(
    {
      kind: "visual:costume",
      costume_id: pack.costume_id,
      character_anchor: pack.character_anchor,
      mesh_ref: pack.mesh_ref,
      palette: pack.palette || [],
      style_weights: pack.style_weights || "",
      label: pack.label || pack.costume_id,
    },
    null,
    2,
  );
}
