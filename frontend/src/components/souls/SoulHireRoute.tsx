"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AgentDepthPanel } from "@/components/souls/AgentDepthPanel";
import { resolveSoulId } from "@/lib/soul-id";
import { getSoul, type SoulRecord } from "@/lib/souls";

export function SoulHireRoute({ id }: { id: string }) {
  const [soulId, setSoulId] = useState("");
  const [soul, setSoul] = useState<SoulRecord | null>(null);
  const [task, setTask] = useState("Check a saved fact and bring back a receipt.");

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      const next = resolveSoulId(id);
      setSoulId(next);
      if (next) getSoul(next).then((payload) => setSoul(payload.soul));
    });
    return () => window.cancelAnimationFrame(frame);
  }, [id]);

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-4 py-8" data-testid="soul-hire">
      <h1 className="text-2xl font-semibold">Hire {soul?.name || "this agent"}</h1>
      <p className="text-sm text-muted-foreground">
        Talk with the agent, read its crests and skills, then request a task. Guild task-for-hire and escrow are not wired on this branch yet.
      </p>
      {soulId ? <AgentDepthPanel soulId={soulId} /> : null}
      <label className="text-sm">
        Task
        <textarea className="mt-1 w-full rounded-2xl border border-border bg-card p-3" value={task} onChange={(event) => setTask(event.target.value)} />
      </label>
      <p className="rounded-2xl border border-dashed border-border p-3 text-sm" data-testid="hire-coming-soon">
        Coming soon: guild task-for-hire and escrow. You can still talk to this agent, or add credits with the existing $5 top-up.
      </p>
      <div className="flex flex-wrap gap-2 text-sm">
        <Link href={`/souls/${soulId}`} className="rounded-full bg-primary px-3 py-1 text-primary-foreground">
          Talk to this agent
        </Link>
        <Link href="/pricing" className="rounded-full border px-3 py-1">
          See plans and top-up
        </Link>
      </div>
    </main>
  );
}
