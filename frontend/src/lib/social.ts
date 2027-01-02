export type Moniker = {
  moniker_id: string;
  alias: string;
  display_alias: string;
  soul_ref: string;
  hub_id: string;
  soul_id: string;
  share_individual: "anonymous" | "alias" | "full";
  share_group: "private" | "contribute" | "open";
  legion: string | null;
  tier_badge: string;
  crest_count: number;
};

export type CommonsPost = {
  post_id: string;
  moniker: string | { id?: string; alias?: string; as?: string; tier?: string; legion?: string };
  asset_type: string;
  asset_ref: string;
  diff: Record<string, unknown>;
  caption: string;
  forked_from: string | null;
  timestamp: number;
};

export type ConsensusPattern = {
  pattern_id: string;
  param: string;
  value: unknown;
  supporters: string[];
  support_count: number;
  confidence: number;
  scope: string;
  status: string;
  why?: string;
  plain_english?: string;
};

export function patternHeadline(pattern: ConsensusPattern): string {
  const count = pattern.support_count || pattern.supporters?.length || 0;
  const choice = String(pattern.value ?? "this choice");
  const topic = String(pattern.param || "look").replace(/_/g, " ");
  return `${count} creators in this hub landed on ${choice} for ${topic}`;
}
