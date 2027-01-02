export const TIER_LABELS: Record<string, string> = {
  VISITOR: "Casual Explorer",
  COMPANION: "Dedicated Companion",
  SPECIALIST: "Guild Specialist",
  ARCHITECT: "Autonomous Orchestrator",
};

export const GUILD_CRESTS = [
  { id: "guild_agent_coder", label: "Agent coder", sector: "agent_sdk" },
  { id: "guild_site_architect", label: "Site architect", sector: "web_forge" },
  { id: "guild_cinema_director", label: "Cinema director", sector: "cinema_studio" },
  { id: "guild_math_prover", label: "Math prover", sector: "math_proofs" },
] as const;

export function tierLabel(tier?: string): string {
  return TIER_LABELS[String(tier || "VISITOR").toUpperCase()] || "Casual Explorer";
}
