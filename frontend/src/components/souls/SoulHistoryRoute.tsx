"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { resolveSoulId } from "@/lib/soul-id";
import { loadHistory, type SoulTurn } from "@/lib/souls";

export function SoulHistoryRoute({ id }: { id: string }) {
  const [soulId, setSoulId] = useState("");
  const [turns, setTurns] = useState<SoulTurn[]>([]);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      const next = resolveSoulId(id);
      setSoulId(next);
      setTurns(next ? loadHistory(next) : []);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [id]);

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-4 px-4 py-8">
      <header className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">History</h1>
        <Link href={`/souls/${soulId}`} className="text-sm text-primary underline">
          Back to talk
        </Link>
      </header>
      {turns.length ? (
        <ol className="space-y-3">
          {turns.map((turn) => (
            <li key={turn.id} className="rounded-2xl border border-border bg-card p-4">
              <div className="text-xs text-muted-foreground">{turn.role === "user" ? "You" : "Soul"}</div>
              <p className="mt-1 text-sm">{turn.text}</p>
            </li>
          ))}
        </ol>
      ) : (
        <p className="text-sm text-muted-foreground">No turns yet. Talk or type with this Soul first.</p>
      )}
    </main>
  );
}
