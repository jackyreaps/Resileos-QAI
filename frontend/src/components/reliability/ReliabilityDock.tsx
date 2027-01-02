"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { conflictRaised, stateChange } from "@/lib/overlay/bus";
import {
  fetchComputeStatus,
  fetchGuardReport,
  fetchGuardStatus,
  fetchTunerStatus,
  type ComputeStatus,
  type GuardStatus,
  type TunerStatus,
} from "@/lib/reliability";

export function ReliabilityDock() {
  const [compute, setCompute] = useState<ComputeStatus | null>(null);
  const [guard, setGuard] = useState<GuardStatus | null>(null);
  const [tuner, setTuner] = useState<TunerStatus | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    function load() {
      Promise.all([
        fetchComputeStatus(),
        fetchGuardStatus(),
        fetchTunerStatus(),
        fetchGuardReport().catch(() => null),
      ])
        .then(([nextCompute, nextGuard, nextTuner, report]) => {
          if (cancelled) return;
          setCompute(nextCompute);
          setGuard(nextGuard);
          setTuner(nextTuner);
          if (nextCompute.shedder.paused_global || nextCompute.shedder.paused_nodes.length) {
            stateChange("compute", "paused", "Dispatch is paused until a person resumes it.");
          } else {
            stateChange("compute", "ready", "Shard dispatch is accepting work.");
          }
          if (report?.anomaly || nextGuard.latest?.status === "ABSTAIN") {
            conflictRaised("residual-guard");
          }
        })
        .catch((err: Error) => {
          if (!cancelled) setError(err.message || "Reliability status is offline.");
        });
    }
    load();
    const timer = window.setInterval(load, 15000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  return (
    <aside className="rounded-3xl border border-border bg-card p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h2 className="text-sm font-medium">Reliability</h2>
        <span className="text-xs text-muted-foreground">Live shard, guard, and tuner</span>
      </div>
      {error ? <p className="text-sm text-muted-foreground">{error}</p> : null}
      <div className="grid gap-3 sm:grid-cols-3">
        <Link href="/compute" className="rounded-2xl border border-border p-3 hover:bg-muted/40">
          <div className="text-xs text-muted-foreground">Compute shards</div>
          <div className="mt-1 text-lg font-semibold">
            {compute ? `${compute.settlement.pending}/${compute.settlement.batch_size}` : "—"}
          </div>
          <p className="text-xs text-muted-foreground">
            {compute?.shedder.paused_global
              ? "Global dispatch paused"
              : compute?.shedder.paused_nodes.length
                ? `Paused: ${compute.shedder.paused_nodes.join(", ")}`
                : "Dispatch open"}
          </p>
        </Link>
        <Link href="/guard" className="rounded-2xl border border-border p-3 hover:bg-muted/40">
          <div className="text-xs text-muted-foreground">Residual guard</div>
          <div className="mt-1 text-lg font-semibold">{guard?.latest?.gate || "OK"}</div>
          <p className="text-xs text-muted-foreground">
            {guard ? `${guard.events} inspect(s), ${guard.window_seconds / 60} min window` : "Waiting"}
          </p>
        </Link>
        <Link href="/tuner" className="rounded-2xl border border-border p-3 hover:bg-muted/40">
          <div className="text-xs text-muted-foreground">Dream tuner</div>
          <div className="mt-1 text-lg font-semibold">{tuner?.suggestions.length ?? 0}</div>
          <p className="text-xs text-muted-foreground">Suggestions waiting on a person</p>
        </Link>
      </div>
    </aside>
  );
}
