"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AgentDepthPanel } from "@/components/souls/AgentDepthPanel";
import { MedallionAvatar } from "@/components/souls/MedallionAvatar";
import { api } from "@/lib/api";
import { resolveSoulId } from "@/lib/soul-id";
import { getSoul, type SoulRecord } from "@/lib/souls";
import type { Moniker } from "@/lib/social";

export function SoulProfileRoute({ id }: { id: string }) {
  const [soulId, setSoulId] = useState("");
  const [soul, setSoul] = useState<SoulRecord | null>(null);
  const [moniker, setMoniker] = useState<Moniker | null>(null);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      const next = resolveSoulId(id);
      setSoulId(next);
      if (!next) return;
      getSoul(next).then((payload) => setSoul(payload.soul));
      api<{ moniker?: Moniker | null }>(`/api/social/moniker?hub_id=studio&soul_id=${encodeURIComponent(next)}`)
        .then((payload) => setMoniker(payload.moniker || null))
        .catch(() => setMoniker(null));
    });
    return () => window.cancelAnimationFrame(frame);
  }, [id]);

  const hidden = moniker?.share_individual === "anonymous" || moniker?.share_group === "private";
  const name = hidden ? "A private Soul" : soul?.name || "Soul";

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-4 py-8" data-testid="soul-profile">
      <div className="flex items-center gap-3">
        <MedallionAvatar state="idle" micLevel={0} size={72} label={name} />
        <div>
          <h1 className="text-2xl font-semibold">{name}</h1>
          <p className="text-sm text-muted-foreground">{hidden ? "Sharing is set to hide this profile." : soul?.role_title || "Interactive agent"}</p>
        </div>
      </div>
      {soulId ? <AgentDepthPanel soulId={soulId} /> : null}
      <div className="flex flex-wrap gap-2 text-sm">
        <Link href={`/souls/${soulId}`} className="rounded-full bg-primary px-3 py-1 text-primary-foreground">
          Talk to this agent
        </Link>
        <Link href={`/souls/${soulId}/hire`} className="rounded-full border px-3 py-1">
          Hire
        </Link>
        <Link href={`/souls/${soulId}/chronicle`} className="rounded-full border px-3 py-1">
          Receipts
        </Link>
      </div>
    </main>
  );
}
