export type Triple = {
  subject?: string;
  relation?: string;
  obj?: string;
  s?: string;
  r?: string;
  o?: string;
  provenance?: string;
  source?: string;
  valid_from?: string | null;
  valid_to?: string | null;
};

export type Hop = {
  hop?: number;
  subject?: string;
  relation?: string;
  obj?: string;
  status?: string;
  provenance?: string;
  source?: string;
  label?: string;
};

export type Claim = {
  side?: string;
  obj?: string;
  label?: string;
  relation?: string;
  subject?: string;
  provenance?: string;
  source?: string;
  valid_from?: string | null;
  valid_to?: string | null;
};

export type LearnedProposal = {
  subject?: string;
  relation?: string;
  obj?: string;
  source?: string;
  confirm_allowed?: boolean;
  read_only?: boolean;
  pill?: string;
};

export type SourceChip = {
  title?: string;
  url?: string;
  snippet?: string;
  origin_label?: string;
  attestation?: string;
};

export type LearnFeedback = {
  wrote?: boolean;
  verified?: boolean;
  pill?: string;
  undo?: boolean;
  needs_confirmation?: boolean;
  subject?: string;
  relation?: string;
  obj?: string;
  hub_id?: string;
};

export type ChatReply = {
  status?: string;
  value?: string;
  reply_text?: string;
  answer?: string;
  verified?: boolean;
  query?: string;
  hub_id?: string;
  demo?: boolean;
  checkpoint_hash?: string;
  latency_ms?: number;
  hops?: Hop[];
  path?: Hop[] | string[];
  claims?: Claim[];
  conflict?: { claims?: Claim[] } | null;
  learned_proposals?: LearnedProposal[];
  proposed_triples?: LearnedProposal[];
  learn_feedback?: LearnFeedback;
  sources?: SourceChip[];
  from_web?: boolean;
  save_offer?: boolean;
  attestation?: string;
  search?: { query?: string; results?: SourceChip[]; fallback_used?: string | null };
  assist?: ChatReply;
};

export type WorldStatus = {
  world?: string;
  facts?: number;
  fingerprint?: string;
  verified_truths?: number;
  helical_cycle_count?: number;
  active_feat_layer?: number;
  live_sessions?: number;
  latency_ms?: number;
  latency_kind?: string;
  read_only?: boolean;
  wrote?: boolean;
};

export type TemplateRow = {
  id: string;
  title: string;
  summary?: string;
  hub_id?: string;
  triple_count?: number;
  snapshot_bytes?: number;
  triples?: Triple[];
  timeline?: Checkpoint[];
  consolidation?: Consolidation;
  starters?: { id: string; prompt: string; hint?: string }[];
};

export type Consolidation = {
  template_id?: string;
  derived_count?: number;
  triple_count?: number;
  derived?: Array<{ start?: string; end?: string; via?: string[] }>;
  summary?: string;
};

export type Checkpoint = {
  state_step?: number;
  checkpoint_hash?: string;
  prev_checkpoint_hash?: string;
  summary?: string;
};

export type DreamEvolutionItem = {
  item_id: string;
  category: "verbal" | "visual" | "video" | "voice" | string;
  title: string;
  description: string;
  confidence?: number;
  attestation?: string;
  checkpoint_hash?: string;
  kept_count?: number;
  support_count?: number;
  render_tier?: string;
};

export type ActiveVisualRecipe = {
  recipe_id?: string;
  kept_count?: number;
  keep_score?: number;
  parameters?: Record<string, unknown>;
  render_tier?: string;
  equipped_costume?: string | null;
  attestation?: string;
  version?: number;
};

export type HubUpdatesPayload = {
  hub_id?: string;
  checkpoint_hash?: string;
  evolutions?: DreamEvolutionItem[];
  approved?: DreamEvolutionItem[];
  consolidations?: Consolidation[];
  kept_renders?: number;
  discarded_renders?: number;
  studio_event_count?: number;
  core_fact_count?: number;
  style_version?: number;
  visual_version?: number;
  active_recipe?: ActiveVisualRecipe | null;
  turns_since_last_dream?: number;
  read_only_core?: boolean;
  detail?: string;
};

export type ProofReceipt = {
  format?: string;
  query?: string;
  hops?: Hop[];
  checkpoint_hash?: string;
  timestamp?: number;
  hub_scope?: string;
  status?: string;
  signature?: string;
};
