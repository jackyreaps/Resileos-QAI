"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import { loadCommitment, type CommitmentSnapshot } from "@/lib/commitment";
import type { GuildTracksPayload } from "@/lib/guilds";
import type { TrialsPayload } from "@/lib/chiron";
import { GUILD_CRESTS, tierLabel } from "@/lib/soul/tiers";
import { readParty } from "@/lib/world/presence";

type Chronicle = {
  skills?: Array<{ skill_id?: string } | string>;
  default_tier?: string;
  equipped_costume?: string | null;
  chain_length?: number;
};

export function AgentDepthPanel({ soulId }: { soulId: string }) {
  const [commitment, setCommitment] = useState<CommitmentSnapshot | null>(null);
  const [guilds, setGuilds] = useState<GuildTracksPayload | null>(null);
  const [chronicle, setChronicle] = useState<Chronicle | null>(null);
  const [party, setParty] = useState<string[]>([]);
  const [lessons, setLessons] = useState<string[]>([]);
  const [receipts, setReceipts] = useState<string[]>([]);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setParty(readParty()));
    loadCommitment().then(setCommitment);
    api<GuildTracksPayload>(`/api/guilds/${encodeURIComponent(soulId)}/tracks`)
      .then(setGuilds)
      .catch(() => setGuilds(null));
    api<Chronicle>(`/api/souls/${encodeURIComponent(soulId)}/chronicle`)
      .then(setChronicle)
      .catch(() => setChronicle(null));
    api<TrialsPayload>(`/api/chiron/${encodeURIComponent(soulId)}/trials`)
      .then((payload) =>
        setReceipts(
          payload.trials
            .filter((row) => row.progress.graduation_receipt_hash)
            .map((row) => `${row.trial.title}: ${row.progress.graduation_receipt_hash.slice(0, 12)}…`),
        ),
      )
      .catch(() => setReceipts([]));
    api<{ lessons?: Array<{ lesson?: string } | string> }>(`/api/agents/${encodeURIComponent(soulId)}/hades-lessons`)
      .then((payload) => setLessons((payload.lessons || []).map((row) => (typeof row === "string" ? row : row.lesson || "lesson"))))
      .catch(() => setLessons([]));
    return () => window.cancelAnimationFrame(frame);
  }, [soulId]);

  const skills = (chronicle?.skills || guilds?.skills || []).map((row) => (typeof row === "string" ? row : row.skill_id || "skill"));
  const crests = GUILD_CRESTS.filter((crest) => skills.includes(crest.id) || guilds?.tracks.some((row) => row.crest_skill_id === crest.id && row.progress.status === "GRADUATED"));

  return (
    <section className="rounded-2xl border border-border bg-card p-4" data-testid="agent-depth">
      <h2 className="text-sm font-medium">What this agent can do</h2>
      <dl className="mt-3 grid gap-2 text-xs sm:grid-cols-2">
        <div>
          <dt className="text-muted-foreground">Commitment</dt>
          <dd>{tierLabel(commitment?.tier)}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Picture style</dt>
          <dd>{(chronicle?.default_tier || "2d_medallion").replace(/_/g, " ")}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Party size cap</dt>
          <dd>{commitment?.limits.max_party ?? 1}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Steps left</dt>
          <dd>{commitment?.remaining_steps ?? "—"}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Checkpoint chain</dt>
          <dd>{chronicle?.chain_length ?? 0} entries</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Costume</dt>
          <dd>{chronicle?.equipped_costume || "Default look"}</dd>
        </div>
      </dl>
      <p className="mt-3 text-xs text-muted-foreground">Guild Master Crests</p>
      <ul className="mt-1 flex flex-wrap gap-2 text-xs">
        {GUILD_CRESTS.map((crest) => (
          <li key={crest.id} className={`rounded-full border px-2 py-1 ${crests.some((row) => row.id === crest.id) ? "border-primary" : "border-border text-muted-foreground"}`}>
            {crest.label}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-muted-foreground">Hades skills</p>
      <p className="text-xs">{skills.length ? skills.join(" · ") : "No minted skills yet."}</p>
      <p className="mt-2 text-xs text-muted-foreground">Lessons</p>
      <p className="text-xs">{lessons.length ? lessons.slice(0, 4).join(" · ") : "No saved lessons yet."}</p>
      <p className="mt-2 text-xs text-muted-foreground">Party alongside</p>
      <p className="text-xs">{party.length ? party.join(" · ") : "No party formed."}</p>
      <p className="mt-2 text-xs text-muted-foreground">Verified trial receipts</p>
      <p className="text-xs">{receipts.length ? receipts.join(" · ") : "No trial receipts yet."}</p>
      <p className="mt-2 text-xs text-muted-foreground">Truth checks stay the same at every tier. Payment does not buy accuracy.</p>
    </section>
  );
}
