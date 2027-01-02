"use client";

import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";

type Actor = {
  soul_id?: string;
  role?: string;
  cursor?: { x?: number; y?: number } | null;
  appearance?: { alias?: string; as?: string; id?: string };
  note?: string;
};

type Activity = { seq: number; kind?: string; text?: string; appearance?: { alias?: string; as?: string } };

const ROLES = ["builder", "visitor", "npc"] as const;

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
  const [busy, setBusy] = useState("");
  const lastSent = useRef(0);
  const self = actors.find((actor) => actor.soul_id === soulId || actor.appearance?.id === soulId);
  const canAssign = self?.role === "owner";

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
      const now = Date.now();
      if (now - lastSent.current < 120) return;
      lastSent.current = now;
      void api(`/api/worlds/${encodeURIComponent(worldId)}/presence`, {
        method: "POST",
        body: JSON.stringify({ soul_id: soulId, cursor: { x: event.clientX, y: event.clientY } }),
      }).catch(() => undefined);
    };
    window.addEventListener("pointermove", onMove);
    return () => window.removeEventListener("pointermove", onMove);
  }, [soulId, worldId]);

  async function assignRole(targetSoulId: string, role: string) {
    setBusy(targetSoulId);
    try {
      await api(`/api/worlds/${encodeURIComponent(worldId)}/roles`, {
        method: "POST",
        body: JSON.stringify({ soul_id: targetSoulId, role, actor_soul_id: soulId }),
      });
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change that role.");
    } finally {
      setBusy("");
    }
  }

  return (
    <section className="rounded-2xl border border-border bg-card p-4" data-world-presence={worldId}>
      <h2 className="text-sm font-medium">Live presence</h2>
      {error ? <p className="mt-2 text-xs text-red-600">{error}</p> : null}
      <ul className="mt-2 space-y-2 text-sm">
        {actors.map((actor) => (
          <li key={`${actor.soul_id}-${actor.role}`} className="flex flex-wrap items-center gap-2">
            <span>
              {(actor.appearance?.alias || actor.appearance?.as || "visitor") + ` · ${actor.role}`}
              {actor.note ? ` · ${actor.note}` : ""}
            </span>
            {canAssign && actor.soul_id && actor.soul_id !== soulId ? (
              <span className="flex flex-wrap gap-1">
                {ROLES.map((role) => (
                  <Button
                    key={role}
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={Boolean(busy)}
                    onClick={() => assignRole(actor.soul_id || "", role)}
                  >
                    Make {role}
                  </Button>
                ))}
              </span>
            ) : null}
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
        {actors.map((actor) => {
          const x = actor.cursor?.x || 0;
          const y = actor.cursor?.y || 0;
          const mine = actor.soul_id === soulId || actor.appearance?.id === soulId;
          if (!actor.cursor || mine || (x === 0 && y === 0)) return null;
          return (
            <span
              key={`cursor-${actor.soul_id}`}
              className="absolute rounded-full bg-primary px-2 py-0.5 text-[10px] text-primary-foreground"
              style={{ left: x, top: Math.max(56, y) }}
            >
              {actor.appearance?.alias || actor.appearance?.as || "visit"}
            </span>
          );
        })}
      </div>
    </section>
  );
}
