export type WorldGenre =
  | "mystery_investigation"
  | "rpg_campaign"
  | "logic_arena"
  | "collaborative_sandbox"
  | "specialist_hub";

export const GENRE_LABELS: Record<WorldGenre, string> = {
  mystery_investigation: "Mystery Investigation",
  rpg_campaign: "RPG Campaign",
  logic_arena: "Logic Arena",
  collaborative_sandbox: "Collaborative Sandbox",
  specialist_hub: "Specialist Hub",
};

export const COVER_RECIPES = [
  { id: "recipe:harbor_dusk", label: "Harbor dusk", colors: ["#0f172a", "#1d4ed8", "#f59e0b"] },
  { id: "recipe:oracle_vault", label: "Oracle vault", colors: ["#1e1b4b", "#7c3aed", "#f8fafc"] },
  { id: "recipe:logic_lattice", label: "Logic lattice", colors: ["#042f2e", "#0f766e", "#99f6e4"] },
  { id: "recipe:sandbox_meadow", label: "Sandbox meadow", colors: ["#14532d", "#65a30d", "#fef9c3"] },
  { id: "recipe:guild_atelier", label: "Guild atelier", colors: ["#431407", "#c2410c", "#ffedd5"] },
] as const;

export type WorldMetrics = {
  target_id: string;
  target_type: string;
  verified_quest_clears: number;
  active_visiting_souls: number;
  fork_remix_count: number;
  structural_integrity_score: number;
  popularity_rank_score: number;
};

export type WorldCard = {
  world_id: string;
  title: string;
  summary: string;
  genre: WorldGenre;
  cover_recipe_id: string;
  creator_id: string;
  creator_handle: string;
  forked_from_world_id?: string | null;
  quest_count: number;
  metrics: WorldMetrics;
  likes?: number;
  preview?: {
    residual_hash?: string;
    scene_graph_hash?: string;
    render_hash?: string;
    render_status?: string;
  };
  share_path: string;
};

export type QuestTrigger = {
  trigger_id: string;
  title: string;
  required_derivations: string[];
  reward_trophy_id: string;
  reward_xp_steps?: number;
};

export type WorldDraft = {
  draft_id: string;
  revision: number;
  title: string;
  summary: string;
  genre: WorldGenre;
  cover_recipe_id: string;
  creator_id: string;
  creator_handle: string;
  world_triples: string[][];
  quest_triggers: QuestTrigger[];
  recommended_soul_skills: string[];
  slug?: string;
};

export type ScenePreview = {
  world_id: string;
  title?: string;
  genre?: string;
  nodes: Record<
    string,
    {
      node_id: string;
      transform: number[];
      mesh_ref: string;
      lighting_bake?: number[];
      label?: string;
    }
  >;
  edges: Array<{ from: string; to: string; relation?: string }>;
  lighting?: Record<string, number[]>;
  terrain?: { seed: number; size: number; resolution: number; heights: number[] };
  locations?: string[];
  meta?: {
    residual_hash?: string;
    scene_graph_hash?: string;
    render_hash?: string;
    render_status?: string;
  };
};

export type WorldSession = {
  session_id: string;
  world_id: string;
  soul_id: string;
  soul_name?: string;
  world_title?: string;
  isolation_mode: string;
  active_quests: QuestTrigger[];
  preview: ScenePreview;
  triples: string[][];
  proven: string[];
  visited: string[];
};

export const DRAFT_STORAGE_KEY = "resileos.worlds.draft.v1";

export function emptyDraft(owner = "anon"): WorldDraft {
  return {
    draft_id: "local-draft",
    revision: 1,
    title: "",
    summary: "",
    genre: "mystery_investigation",
    cover_recipe_id: COVER_RECIPES[1].id,
    creator_id: owner,
    creator_handle: owner,
    world_triples: [["harbor", "contains", "notice_board"]],
    quest_triggers: [
      {
        trigger_id: "quest:unlock_oracle_vault",
        title: "Unlock the Oracle Vault",
        required_derivations: ["bronze_seal_mark"],
        reward_trophy_id: "trophy:draft:oracle",
        reward_xp_steps: 10,
      },
    ],
    recommended_soul_skills: [],
  };
}

export function coverFor(recipeId: string) {
  return COVER_RECIPES.find((item) => item.id === recipeId) || COVER_RECIPES[0];
}

export function integrityPct(score: number): string {
  return `${Math.round(Math.max(0, Math.min(1, score)) * 100)}%`;
}

export function integrityLabel(metrics: WorldMetrics): string {
  if (!metrics.active_visiting_souls && !metrics.verified_quest_clears && !metrics.fork_remix_count) {
    return "No visits yet";
  }
  return `Integrity ${integrityPct(metrics.structural_integrity_score)}`;
}

export function shareUrl(worldId: string): string {
  if (typeof window === "undefined") return `/worlds/play?id=${encodeURIComponent(worldId)}`;
  const url = new URL("/worlds/play", window.location.origin);
  url.searchParams.set("id", worldId);
  return url.toString();
}
