"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import { resolveSoulId } from "@/lib/soul-id";

type Chronicle = {
  soul_id: string;
  name?: string;
  birth_hash?: string;
  checkpoint_hash?: string;
  chain_length?: number;
  derivations?: number;
  events?: Array<{ kind: string; label: string }>;
};

export function SoulChronicleRoute({ id }: { id: string }) {
  const [soulId, setSoulId] = useState("");
  const [data, setData] = useState<Chronicle | null>(null);
  const [error, setError] = useState("");

  function load(nextId: string) {
    setError("");
    api<Chronicle>(`/api/souls/${encodeURIComponent(nextId)}/chronicle`)
      .then(setData)
      .catch((err: Error) => setError(err.message || "Chronicle is unavailable."));
  }

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      const next = resolveSoulId(id);
      setSoulId(next);
      if (next) load(next);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [id]);

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-4 px-4 py-8">
      <header className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Chronicle</h1>
        <Link href={`/souls/${soulId}`} className="text-sm text-primary underline">
          Back to talk
        </Link>
      </header>
      {error ? (
        <p className="text-sm text-red-600">
          {error}{" "}
          <button type="button" className="underline" onClick={() => soulId && load(soulId)}>
            Retry
          </button>
        </p>
      ) : null}
      {!data && !error ? <p className="text-sm text-muted-foreground">Reading this Soul’s history…</p> : null}
      {data ? (
        <>
          <ol className="space-y-3">
            {(data.events || []).map((event) => (
              <li key={`${event.kind}-${event.label}`} className="rounded-2xl border border-border bg-card p-4">
                <div className="text-xs uppercase tracking-wide text-muted-foreground">{event.kind}</div>
                <p className="mt-1 text-sm">{event.label}</p>
              </li>
            ))}
          </ol>
          <p className="text-xs text-muted-foreground">
            Verified derivations: {data.derivations ?? 0}. Checkpoint chain: {data.chain_length ?? 0} entries.
            {data.checkpoint_hash ? ` Latest ${data.checkpoint_hash.slice(0, 8)}…` : ""}
          </p>
        </>
      ) : null}
    </main>
  );
}
