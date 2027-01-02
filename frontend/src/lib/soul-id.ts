export const STATIC_SOUL_IDS = ["_", "research_fact_audit", "3d_studio_director"] as const;

export function soulStaticParams() {
  return STATIC_SOUL_IDS.map((id) => ({ id }));
}

export function resolveSoulId(paramId: string): string {
  const decoded = decodeURIComponent(paramId || "");
  if (typeof window === "undefined") return decoded === "_" ? "" : decoded;
  const parts = window.location.pathname.split("/").filter(Boolean);
  if (parts[0] === "souls" && parts[1] && parts[1] !== "_") return decodeURIComponent(parts[1]);
  return decoded === "_" ? "" : decoded;
}
