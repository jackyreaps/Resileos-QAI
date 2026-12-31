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

export function readAcademySession(): { soulId: string; trialId: string } {
  if (typeof window === "undefined") return { soulId: "", trialId: "" };
  return {
    soulId: window.localStorage.getItem(ACADEMY_SOUL_KEY) || "",
    trialId: window.localStorage.getItem(ACADEMY_TRIAL_KEY) || "",
  };
}
