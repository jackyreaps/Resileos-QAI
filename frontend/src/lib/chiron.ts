export type TrialObjective = { id: string; label: string };

export type ChironTrial = {
  trial_id: string;
  order_index: number;
  app_target: string;
  title: string;
  subtitle: string;
  href: string;
  contextual_chips: string[];
  objectives: TrialObjective[];
  reward_skill_id: string;
};

export type TrialProgress = {
  soul_id: string;
  trial_id: string;
  status: "LOCKED" | "AVAILABLE" | "IN_PROGRESS" | "GRADUATED";
  steps_consumed: number;
  objectives_met: string[];
  graduation_receipt_hash: string;
  completed_at_checkpoint: string;
};

export type TrialRow = {
  trial: ChironTrial;
  progress: TrialProgress;
  billing_rate: string;
  render_tier: string;
};

export type TrialsPayload = {
  soul_id: string;
  soul?: { soul_id: string; name?: string; default_tier?: string } | null;
  trials: TrialRow[];
  active: TrialRow | null;
  step_cost_multiplier: number;
  render_tier: string;
  skills: Array<{ skill_id: string; attestation?: string; last_verified_checkpoint?: string }>;
};

export const ACADEMY_SOUL_KEY = "chiron.activeSoul";
export const ACADEMY_TRIAL_KEY = "chiron.activeTrial";

export function rememberAcademySession(soulId: string, trialId?: string) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(ACADEMY_SOUL_KEY, soulId);
  if (trialId) window.localStorage.setItem(ACADEMY_TRIAL_KEY, trialId);
}

export const APP_TRIAL_BY_PATH: Array<{ prefix: string; trialId: string; title: string }> = [
  { prefix: "/chat", trialId: "trial_01_memory_hall", title: "The Hall of Verified Memory" },
  { prefix: "/studio/cinema", trialId: "trial_11_cinema_cut", title: "Cut a cinema beat" },
  { prefix: "/studio", trialId: "trial_02_studio_forge", title: "The Studio Forge" },
  { prefix: "/crawler", trialId: "trial_03_spectral_labyrinth", title: "The Spectral Labyrinth" },
  { prefix: "/characters", trialId: "trial_04_styx_arena", title: "The Styx Task Arena" },
  { prefix: "/souls", trialId: "trial_05_souls_talk", title: "Talk with a Soul" },
  { prefix: "/hubs", trialId: "trial_06_hubs_share", title: "Share a hub" },
  { prefix: "/commons", trialId: "trial_07_commons_remix", title: "Remix in Commons" },
  { prefix: "/academy/guilds", trialId: "trial_08_guild_tracks", title: "Open a guild track" },
  { prefix: "/proof", trialId: "trial_09_proof_receipt", title: "Check a receipt" },
  { prefix: "/files", trialId: "trial_10_files_keep", title: "Keep a file" },
  { prefix: "/game", trialId: "trial_12_play_world", title: "Play the small world" },
  { prefix: "/video", trialId: "trial_13_video_board", title: "Step a storyboard" },
  { prefix: "/docs", trialId: "trial_14_docs_read", title: "Read the docs" },
  { prefix: "/improve", trialId: "trial_15_improve_report", title: "Report a problem" },
];

export function trialForPath(pathname: string): { prefix: string; trialId: string; title: string } | null {
  const path = pathname.replace(/\/$/, "") || "/";
  return APP_TRIAL_BY_PATH.find((row) => path === row.prefix || path.startsWith(`${row.prefix}/`) || path.startsWith(row.prefix)) || null;
}

export function readAcademySession(): { soulId: string; trialId: string } {
  if (typeof window === "undefined") return { soulId: "", trialId: "" };
  return {
    soulId: window.localStorage.getItem(ACADEMY_SOUL_KEY) || "",
    trialId: window.localStorage.getItem(ACADEMY_TRIAL_KEY) || "",
  };
}
