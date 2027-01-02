import { api } from "@/lib/api";

export type CommitmentSnapshot = {
  tier: string;
  souls: number;
  worlds: number;
  remaining_steps: number;
  limits: {
    max_souls: number;
    max_party: number;
    max_worlds: number;
    steps: number;
    tier_cap?: string;
    render_tier_cap?: string;
    obols?: number;
  };
  step_costs: Record<string, number>;
  pay_to_win: boolean;
};

export async function loadCommitment(): Promise<CommitmentSnapshot | null> {
  try {
    return await api<CommitmentSnapshot>("/api/agents/commitment");
  } catch {
    return null;
  }
}

export function renderCap(snapshot: CommitmentSnapshot | null): string {
  return snapshot?.limits.render_tier_cap || snapshot?.limits.tier_cap || "2d_medallion";
}
