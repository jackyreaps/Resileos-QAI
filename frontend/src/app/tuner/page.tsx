"use client";

import { useEffect, useState } from "react";

import { ReliabilityDock } from "@/components/reliability/ReliabilityDock";
import { Button } from "@/components/ui/button";
import { approveTuner, fetchTunerStatus, suggestTuner, type TunerStatus } from "@/lib/reliability";
import { approvalNeeded } from "@/lib/overlay/bus";

export default function TunerPage() {
  const [status, setStatus] = useState<TunerStatus | null>(null);
  const [message, setMessage] = useState("");

  async function refresh() {
    setStatus(await fetchTunerStatus());
  }

  useEffect(() => {
    let cancelled = false;
    fetchTunerStatus()
      .then((data) => {
        if (!cancelled) setStatus(data);
      })
      .catch((err: Error) => {
        if (!cancelled) setMessage(err.message || "Tuner status failed");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function makeSuggestion() {
    const suggestion = await suggestTuner();
    approvalNeeded("dream-tuner", { id: suggestion.id, plain: suggestion.plain });
    setMessage(suggestion.plain || "Suggestion ready for a person.");
    await refresh();
  }

  async function approve(id: string) {
    await approveTuner(id);
    setMessage("Approved. contracts.py regenerates from the locked generator. Invariants stay unchanged.");
    await refresh();
  }

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-10">
      <header>
        <h1 className="text-3xl font-semibold">Dream-cycle tuner</h1>
        <p className="mt-2 text-muted-foreground">
          Seven days of metrics become a report, then a suggestion. A person approves. Parameters may change. Invariants never do.
        </p>
      </header>
      <ReliabilityDock />
      <section className="rounded-3xl border border-border bg-card p-5">
        <Button type="button" onClick={makeSuggestion}>
          Build a suggestion
        </Button>
        {message ? <p className="mt-3 text-sm text-muted-foreground">{message}</p> : null}
        <ul className="mt-5 grid gap-3">
          {(status?.suggestions || []).map((suggestion) => (
            <li key={suggestion.id} className="rounded-2xl border border-border p-4">
              <div className="font-medium">{suggestion.id}</div>
              <p className="text-sm text-muted-foreground">{suggestion.plain}</p>
              <p className="mt-1 text-xs text-muted-foreground">Status: {suggestion.status}</p>
              {suggestion.status !== "approved" ? (
                <Button type="button" className="mt-3" onClick={() => approve(suggestion.id)}>
                  Approve
                </Button>
              ) : null}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
