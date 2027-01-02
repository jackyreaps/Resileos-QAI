"use client";

import { useEffect, useState } from "react";

import { ReliabilityDock } from "@/components/reliability/ReliabilityDock";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { fetchComputeStatus, type ComputeStatus } from "@/lib/reliability";

export default function ComputePage() {
  const [status, setStatus] = useState<ComputeStatus | null>(null);
  const [message, setMessage] = useState("");

  async function refresh() {
    setStatus(await fetchComputeStatus());
  }

  useEffect(() => {
    let cancelled = false;
    fetchComputeStatus()
      .then((data) => {
        if (!cancelled) setStatus(data);
      })
      .catch((err: Error) => {
        if (!cancelled) setMessage(err.message || "Compute status failed");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function runSample() {
    setMessage("");
    try {
      const dispatched = await api<{ status: string; shard?: { shard_id: string } }>("/api/v1/compute/dispatch", {
        method: "POST",
        body: JSON.stringify({ creator_id: "local", input: { work: "sample-shard", at: Date.now() } }),
      });
      if (dispatched.shard?.shard_id) {
        await api("/api/v1/compute/complete", {
          method: "POST",
          body: JSON.stringify({ shard_id: dispatched.shard.shard_id }),
        });
      }
      await refresh();
      setMessage(dispatched.status === "paused" ? "Dispatch is paused. A person must resume it." : "Sample shard verified.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Dispatch failed");
    }
  }

  async function resumeNode() {
    const node = status?.shedder.paused_nodes[0];
    if (!node) return;
    await api("/api/v1/compute/resume", {
      method: "POST",
      body: JSON.stringify({ human: true, node_id: node }),
    });
    await refresh();
  }

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-10">
      <header>
        <h1 className="text-3xl font-semibold">Compute shards</h1>
        <p className="mt-2 text-muted-foreground">
          Deterministic verification, 50-shard merit settlement, 10% decay, and a per-node pause when invalid work goes over 25%.
        </p>
      </header>
      <ReliabilityDock />
      <section className="rounded-3xl border border-border bg-card p-5">
        <div className="flex flex-wrap gap-3">
          <Button type="button" onClick={runSample}>
            Run a sample shard
          </Button>
          <Button type="button" variant="outline" onClick={resumeNode} disabled={!status?.shedder.paused_nodes.length}>
            Resume paused node
          </Button>
        </div>
        {message ? <p className="mt-3 text-sm text-muted-foreground">{message}</p> : null}
        <dl className="mt-5 grid gap-3 sm:grid-cols-3">
          <div>
            <dt className="text-xs text-muted-foreground">Nodes</dt>
            <dd className="text-lg font-semibold">{status?.nodes.length ?? 0}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">In flight</dt>
            <dd className="text-lg font-semibold">{status?.inflight ?? 0}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Settled batches</dt>
            <dd className="text-lg font-semibold">{status?.settlement.settled_batches ?? 0}</dd>
          </div>
        </dl>
      </section>
    </main>
  );
}
