"use client";

import { useEffect, useState } from "react";

import { api, sessionUrl } from "@/lib/api";
import type { WorldStatus } from "@/lib/types";

export function HomePulse() {
  const [status, setStatus] = useState<WorldStatus | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api<WorldStatus>(sessionUrl("demo/world-status"))
      .then((data) => {
        if (!cancelled) setStatus(data);
      })
      .catch((err: Error) => {
        if (!cancelled) setError(err.message || "World status is unavailable.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) {
    return <p className="text-sm text-muted-foreground">{error}</p>;
  }
  if (!status) {
    return <p className="text-sm text-muted-foreground">Reading the live sample world…</p>;
  }

  const items = [
    status.facts != null ? { label: "Saved facts", value: String(status.facts) } : null,
    status.latency_ms != null ? { label: "Sample answer", value: `${status.latency_ms} ms` } : null,
    status.verified_truths != null ? { label: "Verified truths", value: String(status.verified_truths) } : null,
    status.live_sessions != null ? { label: "Live sessions", value: String(status.live_sessions) } : null,
  ].filter(Boolean) as { label: string; value: string }[];

  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {items.map((item) => (
        <div key={item.label} className="rounded-2xl border border-border bg-card p-4">
          <div className="text-xs uppercase tracking-wide text-muted-foreground">{item.label}</div>
          <div className="mt-1 font-mono text-2xl">{item.value}</div>
        </div>
      ))}
      {status.read_only ? (
        <p className="sm:col-span-2 lg:col-span-4 text-xs text-muted-foreground">
          The sample world stays read-only. These numbers come from the live status check.
        </p>
      ) : null}
    </div>
  );
}
