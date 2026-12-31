export type GuildTrack = {
  guild_trial_id: string;
  sector: string;
  title: string;
  description: string;
  contextual_chips: string[];
  minted_crest_skill_id: string;
  sample_artifact?: Record<string, unknown>;
};

export type GuildProgress = {
  soul_id: string;
  trial_id: string;
  status: "LOCKED" | "AVAILABLE" | "IN_PROGRESS" | "GRADUATED";
  steps_consumed: number;
  objectives_met: string[];
  graduation_receipt_hash: string;
};

export type GuildTrackRow = {
  track: GuildTrack;
  progress: GuildProgress;
  billing_rate: string;
  sector_unlocked: boolean;
  crest_skill_id: string;
  sample_artifact: Record<string, unknown>;
  community_count: number;
};

export type GuildTracksPayload = {
  soul_id: string;
  soul?: { soul_id: string; name?: string; default_tier?: string } | null;
  foundational_graduated: boolean;
  tracks: GuildTrackRow[];
  step_cost_multiplier: number;
  skills: Array<{ skill_id: string; attestation?: string }>;
};

export type ArtifactDiagnostics = {
  contribution_id?: string;
  signature: string;
  attestation: string;
  strip: string;
  checkpoint: string;
  publishable: boolean;
};

export type CommonsArtifact = {
  contribution_id: string;
  sector: string;
  author_soul_id: string;
  title: string;
  artifact_type: string;
  rslz_payload: Record<string, unknown>;
  attestation: string;
  checkpoint_hash: string;
  strip_status: string;
  diagnostics?: ArtifactDiagnostics;
};

export type CommonsPayload = {
  sector: string;
  hub_id: string;
  artifacts: CommonsArtifact[];
};

export type SubmitResult = {
  status: string;
  billed_steps?: number;
  diagnostics?: string[];
  sector_unlocked?: string;
  receipt?: string;
};
