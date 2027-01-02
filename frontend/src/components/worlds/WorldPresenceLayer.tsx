"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";

type Actor = {
  soul_id?: string;
  role?: string;
  cursor?: { x?: number; y?: number } | null;
  appearance?: { alias?: string; as?: string; id?: string };
  note?: string;
};

type Activity = { seq: number; kind?: string; text?: string; appearance?: { alias?: string; as?: string } };

export function WorldPresenceLayer({
  worldId,
  soulId,
}: {
  worldId: string;
  soulId: string;
}) {
  const [actors, setActors] = useState<Actor[]>([]);
  const [activity, setActivity] = useState<Activity[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!worldId) return;
    let cancelled = false;
    const tick = () => {
      api<{ actors?: Actor[]; activity?: Activity[] }>(
        `/api/worlds/${encodeURIComponent(worldId)}/presence?soul_id=${encodeURIComponent(soulId)}`,
      )
        .then((payload) => {
          if (cancelled) return;
          setActors(payload.actors || []);
          setActivity(payload.activity || []);
          setError("");
        })
        .catch((err: Error) => {
          if (!cancelled) setError(err.message);
        });
    };
    tick();
    const handle = window.setInterval(tick, 1500);
    return () => {
      cancelled = true;
      window.clearInterval(handle);
    };
  }, [soulId, worldId]);

  useEffect(() => {
    if (!worldId || !soulId) return;
    const onMove = (event: PointerEvent) => {
      void api(`/api/worlds/${encodeURIComponent(worldId)}/presence`, {
        method: "POST",
        body: JSON.stringify({ soul_id: soulId, cursor: { x: event.clientX, y: event.clientY } }),
      }).catch(() => undefined);
    };
    window.addEventListener("pointermove", onMove);
    return () => window.removeEventListener("pointermove", onMove);
  }, [soulId, worldId]);

  return (
    <section className="rounded-2xl border border-border bg-card p-4" data-world-presence={worldId}>
      <h2 className="text-sm font-medium">Live presence</h2>
      {error ? <p className="mt-2 text-xs text-red-600">{error}</p> : null}
      <ul className="mt-2 space-y-1 text-sm">
        {actors.map((actor) => (
          <li key={`${actor.soul_id}-${actor.role}`}>
            {(actor.appearance?.alias || actor.appearance?.as || "visitor") + ` · ${actor.role}`}
            {actor.note ? ` · ${actor.note}` : ""}
          </li>
        ))}
      </ul>
      <h3 className="mt-3 text-xs font-medium text-muted-foreground">Activity</h3>
      <ol className="mt-1 space-y-1 text-xs text-muted-foreground">
        {activity.slice(-8).map((row) => (
          <li key={row.seq}>
            {row.appearance?.alias || row.appearance?.as || "someone"} · {row.text || row.kind}
          </li>
        ))}
      </ol>
      <div className="pointer-events-none fixed inset-0 z-30">
        {actors.map((actor) =>
          actor.cursor ? (
            <span
              key={`cursor-${actor.soul_id}`}
              className="absolute rounded-full bg-primary px-2 py-0.5 text-[10px] text-primary-foreground"
              style={{ left: actor.cursor.x || 0, top: actor.cursor.y || 0 }}
            >
              {actor.appearance?.alias || actor.appearance?.as || "visit"}
            </span>
          ) : null,
        )}
      </div>
    </section>
  );
}
