"use client";

import { useEffect, useState } from "react";

import { ReliabilityDock } from "@/components/reliability/ReliabilityDock";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { fetchGuardReport, fetchGuardStatus, type GuardStatus } from "@/lib/reliability";
import { conflictRaised } from "@/lib/overlay/bus";

export default function GuardPage() {
  const [status, setStatus] = useState<GuardStatus | null>(null);
  const [report, setReport] = useState<{ anomaly: boolean; abstain: number; events: number; window_minutes: number } | null>(
    null,
  );
  const [message, setMessage] = useState("");

  async function refresh() {
    const [nextStatus, nextReport] = await Promise.all([fetchGuardStatus(), fetchGuardReport()]);
    setStatus(nextStatus);
    setReport(nextReport);
    if (nextReport.anomaly) conflictRaised("residual-guard");
  }

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchGuardStatus(), fetchGuardReport()])
      .then(([nextStatus, nextReport]) => {
        if (cancelled) return;
        setStatus(nextStatus);
        setReport(nextReport);
        if (nextReport.anomaly) conflictRaised("residual-guard");
      })
      .catch((err: Error) => {
        if (!cancelled) setMessage(err.message || "Guard status failed");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function inspectMissing() {
    const result = await api<{ status: string; reasons: string[] }>("/api/v1/guard/inspect", {
      method: "POST",
      body: JSON.stringify({ residual_hash: "" }),
    });
    setMessage(result.status === "ABSTAIN" ? `ABSTAIN: ${result.reasons.join(", ")}` : result.status);
    if (result.status === "ABSTAIN") conflictRaised("residual-guard");
    await refresh();
  }

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-10">
      <header>
        <h1 className="text-3xl font-semibold">Residual guard</h1>
        <p className="mt-2 text-muted-foreground">
          Incomplete residuals ABSTAIN. A 15-minute report lists defense anomalies, feeds the improvement queue, and keeps AgentEye honest.
        </p>
      </header>
      <ReliabilityDock />
      <section className="rounded-3xl border border-border bg-card p-5">
        <Button type="button" onClick={inspectMissing}>
          Inspect a missing residual
        </Button>
        {message ? <p className="mt-3 text-sm">{message}</p> : null}
        <p className="mt-4 text-sm text-muted-foreground">
          Last gate: {status?.latest?.gate || "none yet"}. Window: {report?.window_minutes ?? 15} minutes.
          Abstain events: {report?.abstain ?? 0}.
        </p>
        {status?.hooks[0]?.queued ? (
          <p className="mt-2 text-sm text-muted-foreground">Latest anomaly was queued for self-improvement review.</p>
        ) : status?.hooks[0]?.plain ? (
          <p className="mt-2 text-sm text-muted-foreground">{status.hooks[0].plain}</p>
        ) : null}
      </section>
    </main>
  );
}
