"use client";

import { useEffect, useState } from "react";

import { loadCommitment, renderCap, type CommitmentSnapshot } from "@/lib/commitment";

const LABELS: Record<string, string> = {
  VISITOR: "Casual Explorer",
  COMPANION: "Dedicated Companion",
  SPECIALIST: "Guild Specialist",
  ARCHITECT: "Autonomous Orchestrator",
};

export function CommitmentCard() {
  const [data, setData] = useState<CommitmentSnapshot | null>(null);
  const [error, setError] = useState("");

  function load() {
    setError("");
    loadCommitment()
      .then((row) => {
        if (!row) setError("Commitment status is unavailable.");
        setData(row);
      })
      .catch((err: Error) => setError(err.message));
  }

  useEffect(() => {
    const frame = window.requestAnimationFrame(load);
    return () => window.cancelAnimationFrame(frame);
  }, []);

  if (error) {
    return (
      <article className="rounded-2xl border border-border bg-card p-4">
        <h2 className="text-sm font-medium">Commitment</h2>
        <p className="mt-2 text-xs text-red-600">{error}</p>
        <button type="button" className="mt-2 text-xs underline" onClick={load}>
          Retry
        </button>
      </article>
    );
  }
  if (!data) {
    return (
      <article className="rounded-2xl border border-border bg-card p-4">
        <h2 className="text-sm font-medium">Commitment</h2>
        <p className="mt-2 text-xs text-muted-foreground">Reading tier and remaining steps…</p>
      </article>
    );
  }

  const cap = renderCap(data);
  return (
    <article className="rounded-2xl border border-border bg-card p-4">
      <h2 className="text-sm font-medium">Commitment · {LABELS[data.tier] || data.tier}</h2>
      <p className="mt-1 text-xs text-muted-foreground">
        Higher tiers buy more Souls, bigger parties, and richer pictures. Truth checks stay the same. Payment does not buy accuracy.
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
        <div>
          <dt className="text-muted-foreground">Souls</dt>
          <dd>
            {data.souls}/{data.limits.max_souls}
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Party size</dt>
          <dd>{data.limits.max_party}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Steps left</dt>
          <dd>{data.remaining_steps}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Picture cap</dt>
          <dd>{cap.replace(/_/g, " ")}</dd>
        </div>
      </dl>
    </article>
  );
}
