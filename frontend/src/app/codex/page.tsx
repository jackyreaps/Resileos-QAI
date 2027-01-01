"use client";

import { useEffect, useState } from "react";

import { CODEX_SEED, codexProgress, readCodex, type CodexEntry } from "@/lib/progress/codex";

export default function CodexPage() {
  const [entries, setEntries] = useState<CodexEntry[]>(CODEX_SEED);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setEntries(readCodex()));
    return () => window.cancelAnimationFrame(frame);
  }, []);

  const progress = codexProgress(entries);
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-10">
      <header>
        <p className="text-sm font-medium text-primary">Collection</p>
        <h1 className="text-3xl font-semibold">Codex</h1>
        <p className="mt-2 text-muted-foreground">
          Skills, costumes, worlds, receipts, and rooms fill in as you use them. {progress.unlocked} of {progress.total} found.
        </p>
      </header>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {entries.map((entry) => (
          <article
            key={entry.id}
            className={`rounded-2xl border p-4 ${entry.unlocked ? "border-primary/40 bg-card" : "border-border bg-muted/40 opacity-70"}`}
          >
            <div className="text-xs uppercase tracking-wide text-muted-foreground">{entry.kind}</div>
            <h2 className="mt-1 font-medium">{entry.unlocked ? entry.title : "Still locked"}</h2>
            <p className="mt-1 text-sm text-muted-foreground">{entry.unlocked ? entry.detail : "Use the matching room to fill this in."}</p>
          </article>
        ))}
      </div>
    </main>
  );
}
