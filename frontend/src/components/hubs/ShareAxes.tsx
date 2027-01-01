"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import { learningToast } from "@/lib/overlay/bus";

const INDIVIDUAL = [
  { id: "anonymous", label: "Anonymous", blurb: "No name leaves this hub." },
  { id: "alias", label: "Alias", blurb: "A chosen name, not the account." },
  { id: "full", label: "Full", blurb: "Show the Soul as itself." },
] as const;

const GROUP = [
  { id: "private", label: "Private", blurb: "Keep group learning inside." },
  { id: "contribute", label: "Contribute", blurb: "Offer patterns. Do not publish kits." },
  { id: "open", label: "Open", blurb: "Share evidence after a safety scrub." },
] as const;

type Moniker = {
  hub_id: string;
  soul_id: string;
  alias?: string;
  share_individual: string;
  share_group: string;
};

const LOCAL_KEY = "resileos.hub.share";

function readLocal(hubId: string): Moniker | null {
  try {
    const all = JSON.parse(window.localStorage.getItem(LOCAL_KEY) || "{}") as Record<string, Moniker>;
    return all[hubId] || null;
  } catch {
    return null;
  }
}

function writeLocal(row: Moniker) {
  try {
    const all = JSON.parse(window.localStorage.getItem(LOCAL_KEY) || "{}") as Record<string, Moniker>;
    all[row.hub_id] = row;
    window.localStorage.setItem(LOCAL_KEY, JSON.stringify(all));
  } catch {
    /* private mode */
  }
}

export function ShareAxes({ hubId = "anon", soulId = "anon" }: { hubId?: string; soulId?: string }) {
  const [moniker, setMoniker] = useState<Moniker>({
    hub_id: hubId,
    soul_id: soulId,
    share_individual: "alias",
    share_group: "contribute",
  });
  const [error, setError] = useState("");

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      const local = readLocal(hubId);
      if (local) setMoniker(local);
      api<{ moniker?: Moniker | null }>(`/api/social/moniker?hub_id=${encodeURIComponent(hubId)}&soul_id=${encodeURIComponent(soulId)}`)
        .then((data) => {
          const row = data.moniker;
          if (row?.share_individual) {
            setMoniker(row);
            writeLocal(row);
          }
        })
        .catch(() => undefined);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [hubId, soulId]);

  async function save(patch: Partial<Moniker>) {
    const next = { ...moniker, ...patch, hub_id: hubId, soul_id: soulId };
    setMoniker(next);
    writeLocal(next);
    try {
      const saved = await api<{ moniker?: Moniker }>("/api/social/moniker", {
        method: "PUT",
        body: JSON.stringify({ ...next, alias: next.alias || "creator", display_alias: next.alias || "creator" }),
      });
      if (saved.moniker) setMoniker(saved.moniker);
      learningToast("Sharing saved", "These two choices stay independent.");
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Saved on this device. The live hub will retry later.");
    }
  }

  return (
    <section className="rounded-2xl border border-border bg-card p-5">
      <h2 className="text-lg font-medium">Sharing for this hub</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Two independent choices: how a person appears, and how the group shares. Open share is evidence only.
      </p>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <fieldset>
          <legend className="text-sm font-medium">How a person appears</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {INDIVIDUAL.map((item) => (
              <button
                key={item.id}
                type="button"
                className={`rounded-full px-3 py-1 text-xs ${moniker.share_individual === item.id ? "bg-primary text-primary-foreground" : "bg-muted"}`}
                onClick={() => void save({ share_individual: item.id })}
              >
                {item.label}
              </button>
            ))}
          </div>
          <p className="mt-2 text-xs text-muted-foreground">
            {INDIVIDUAL.find((item) => item.id === moniker.share_individual)?.blurb}
          </p>
        </fieldset>
        <fieldset>
          <legend className="text-sm font-medium">How the group shares</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {GROUP.map((item) => (
              <button
                key={item.id}
                type="button"
                className={`rounded-full px-3 py-1 text-xs ${moniker.share_group === item.id ? "bg-primary text-primary-foreground" : "bg-muted"}`}
                onClick={() => void save({ share_group: item.id })}
              >
                {item.label}
              </button>
            ))}
          </div>
          <p className="mt-2 text-xs text-muted-foreground">{GROUP.find((item) => item.id === moniker.share_group)?.blurb}</p>
        </fieldset>
      </div>
      {error ? <p className="mt-3 text-xs text-muted-foreground">{error}</p> : null}
    </section>
  );
}
