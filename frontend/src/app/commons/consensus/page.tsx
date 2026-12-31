"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";

import { AgentStrip } from "@/components/characters/AgentStrip";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { patternHeadline, type ConsensusPattern } from "@/lib/social";

export default function CommonsConsensusPage() {
  const [hubId, setHubId] = useState("studio");
  const [patterns, setPatterns] = useState<ConsensusPattern[]>([]);
  const [plain, setPlain] = useState("");
  const [eye, setEye] = useState<"green" | "yellow" | "red">("green");
  const [openId, setOpenId] = useState("");
  const [why, setWhy] = useState("");
  const [overrideNote, setOverrideNote] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async (hub: string) => {
    const payload = await api<{
      patterns?: ConsensusPattern[];
      plain_english?: string;
      agent_eye?: "green" | "yellow" | "red";
    }>(`/api/social/consensus?hub_id=${encodeURIComponent(hub)}`);
    setPatterns(payload.patterns || []);
    setPlain(payload.plain_english || "");
    setEye(payload.agent_eye || "green");
  }, []);

  useEffect(() => {
    let cancelled = false;
    api<{
      patterns?: ConsensusPattern[];
      plain_english?: string;
      agent_eye?: "green" | "yellow" | "red";
    }>(`/api/social/consensus?hub_id=${encodeURIComponent(hubId)}`)
      .then((payload) => {
        if (cancelled) return;
        setPatterns(payload.patterns || []);
        setPlain(payload.plain_english || "");
        setEye(payload.agent_eye || "green");
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [hubId]);

  async function runHubLook() {
    await api("/api/social/hub/dream", { method: "POST", body: JSON.stringify({ hub_id: hubId }) });
    await load(hubId);
  }

  async function showWhy(pattern: ConsensusPattern) {
    const detail = await api<{ why?: string; pattern?: ConsensusPattern }>(
      `/api/social/consensus/${encodeURIComponent(pattern.pattern_id)}?hub_id=${encodeURIComponent(hubId)}`,
    );
    setOpenId(pattern.pattern_id);
    setWhy(detail.why || detail.pattern?.why || patternHeadline(pattern));
  }

  async function keepMine(pattern: ConsensusPattern) {
    const result = await api<{ value?: unknown }>(
      `/api/social/consensus/${encodeURIComponent(pattern.pattern_id)}/override`,
      {
        method: "POST",
        body: JSON.stringify({ hub_id: hubId, value: "my-own-look" }),
      },
    );
    setOverrideNote(`Your character keeps ${String(result.value)}. The hub suggestion stays optional.`);
  }

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-col gap-6 px-4 py-10">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm text-primary">Shared starting points</p>
          <h1 className="text-3xl font-semibold tracking-tight">What this hub is agreeing on</h1>
          <p className="mt-2 max-w-2xl text-muted-foreground">
            These are suggestions, not rules. Tap a card to see why it showed up, or keep your own look.
          </p>
        </div>
        <AgentStrip name="Hub mood" red={eye === "red"} blink={eye === "yellow"} widen={eye !== "green"} />
      </div>
      {error ? <p className="text-sm text-red-700">{error}</p> : null}
      <div className="flex flex-wrap gap-2">
        <input
          className="rounded-xl border border-border bg-background px-3 py-2 text-sm"
          value={hubId}
          onChange={(event) => setHubId(event.target.value)}
        />
        <Button type="button" onClick={runHubLook}>
          Check this hub
        </Button>
        <Button type="button" variant="outline" asChild>
          <Link href="/commons">Back to the feed</Link>
        </Button>
      </div>
      <p className="text-sm text-muted-foreground">{plain}</p>
      {overrideNote ? <p className="text-sm">{overrideNote}</p> : null}
      <div className="space-y-3">
        {patterns.filter((row) => row.status === "promoted" || row.status === "candidate").length === 0 ? (
          <p className="text-sm text-muted-foreground">No shared starting point yet.</p>
        ) : (
          patterns
            .filter((row) => row.status === "promoted" || row.status === "candidate")
            .map((pattern) => (
              <article key={pattern.pattern_id} className="rounded-2xl border border-border bg-card p-4">
                <button type="button" className="text-left text-base font-medium" onClick={() => showWhy(pattern)}>
                  {patternHeadline(pattern)}
                </button>
                <p className="mt-1 text-xs text-muted-foreground">
                  {pattern.status === "promoted" ? "Suggested for new work" : "Still gathering agreement"}
                </p>
                {openId === pattern.pattern_id ? <p className="mt-2 text-sm">{why}</p> : null}
                <div className="mt-3">
                  <Button type="button" size="sm" variant="outline" onClick={() => keepMine(pattern)}>
                    Keep my own look
                  </Button>
                </div>
              </article>
            ))
        )}
      </div>
    </main>
  );
}
